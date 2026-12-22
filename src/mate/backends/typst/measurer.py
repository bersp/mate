"""Typst measurer: element sizes and inline positions from an in-process Typst
query, backed by the font-family check and a persistent size cache."""

from __future__ import annotations

import atexit
import hashlib
import json
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

import typst

from ...cache import CACHE_DIR
from ...config import config
from ...core.element import anchor_offsets, union_bbox
from ...elements.group import Group
from ...elements.image import Image
from ...elements.text import Text
from ...elements.video import Video
from .markup import (
    _FONTS_DIR,
    TypstError,
    _bare,
    _bundled_font_directory,
    _font_paths,
    _format_typst_error,
    _leaf_markup,
    _leaf_text_markup,
    _math_run_markup,
    _preamble,
    _render_placed,
    _transformed_size,
    _typst_diagnostics,
    _wrap_align,
    _wrap_line_gap,
    _wrap_max_width,
    _wrap_move,
    _wrap_text_attrs,
    _wrap_transforms,
)

if TYPE_CHECKING:
    from ...core.element import Element


# Resolvable family names per ``font_paths`` set, cached.
_FONT_FAMILIES: dict[tuple[str, ...], frozenset[str]] = {}

# Content signature of the font files per ``font_paths`` set, cached.
_FONT_SIGNATURES: dict[tuple[str, ...], str] = {}


def _font_signature() -> str:
    """Hash the font files reachable from ``_font_paths()`` by path, size and mtime.

    Two runs share a measurement only when they typeset against the same fonts;
    this catches an added, removed, or re-saved face (even a metric-only edit
    that leaves the family name unchanged). Typst's embedded faces are covered
    by the compiler version folded into the cache key separately.
    """
    key = tuple(_font_paths())
    signature = _FONT_SIGNATURES.get(key)
    if signature is None:
        h = hashlib.sha256()
        for directory in key:
            base = Path(directory)
            if not base.is_dir():
                continue
            for file in sorted(base.rglob("*")):
                if file.is_file():
                    stat = file.stat()
                    h.update(str(file).encode("utf-8"))
                    h.update(f"\0{stat.st_size}\0{stat.st_mtime_ns}\0".encode())
        signature = h.hexdigest()
        _FONT_SIGNATURES[key] = signature
    return signature


def _available_font_families() -> frozenset[str]:
    """Family names Typst resolves from embedded faces and ``_font_paths()``."""
    key = tuple(_font_paths())
    families = _FONT_FAMILIES.get(key)
    if families is None:
        enumerated = typst.Fonts(
            include_system_fonts=False,
            include_embedded_fonts=True,
            font_paths=list(key),
        )
        families = frozenset(enumerated.families())
        _FONT_FAMILIES[key] = families
    return families


def _bundled_font_families() -> frozenset[str]:
    """Family names of every font file in ``fonts/``, loaded or not."""
    enumerated = typst.Fonts(
        include_system_fonts=False,
        include_embedded_fonts=False,
        font_paths=[str(_FONTS_DIR)],
    )
    return frozenset(enumerated.families())


def _assert_fonts_available(fonts: set[str]) -> None:
    """Raise if any of ``fonts`` is not a resolvable family.

    Matching is case-insensitive, like Typst's font lookup. A bundled family
    that is not loaded gets a message with the line that loads it.
    """
    families = _available_font_families()
    available_lower = {f.lower() for f in families}
    missing = sorted(f for f in fonts if f.lower() not in available_lower)
    bundled = [f for f in missing if _bundled_font_directory(f) is not None]
    if bundled:
        names = ", ".join(bundled)
        raise ValueError(
            f"Font(s) not loaded: {names}. mate includes them and loads the ones "
            f"a presentation asks for: write fonts: [{names}] in the front matter, or "
            f"fonts = {bundled} in the template class that uses them."
        )
    if missing:
        available = ", ".join(sorted(families | _bundled_font_families()))
        raise ValueError(
            f"Font(s) not found: {missing}. Add the directory holding the font "
            f"file(s) to config.font_paths (or the front-matter 'font_paths:' "
            f"list). Available families: {available}."
        )


_CACHE_MEASURE_DB = CACHE_DIR / "measure_cache.json"

# Bumped whenever the measurement markup emitted for a size record changes, so
# entries written by an older emission scheme are not read back.
_CACHE_FORMAT_VERSION = "1"


def _image_signature(el: Element) -> str:
    """Signature of the image file ``el`` draws, empty for an element with none.

    An :class:`Image` body names its file by path, and the size it measures to
    follows the file's aspect ratio; a :class:`Video` body is its preview
    file. The file's size and mtime tie that measurement to the bytes on disk,
    the way :func:`_font_signature` ties a text measurement to the face it
    resolves against. A missing file raises :class:`ValueError`.
    """
    if isinstance(el, Image):
        path = el.path
    elif isinstance(el, Video):
        path = el.preview
    else:
        return ""
    file = Path(path)
    if not file.is_file():
        if isinstance(el, Video):
            raise ValueError(
                f"Video: no such preview file: {path!r} (for {el.path!r})"
            )
        raise ValueError(f"{type(el).__name__}: no such file: {path!r}")
    stat = file.stat()
    return f"{stat.st_size}\0{stat.st_mtime_ns}"


def _size_cache_key(
    body: str, font_signature: str, preamble: str, image_signature: str
) -> str:
    """Content key for the isolated size of an element measured as ``body``.

    The isolated ``(w, h)`` is a pure function of the Typst ``body`` handed to
    ``measure(...)``, the ``preamble`` its markup is typeset under, the fonts it
    resolves against, the image file it draws, and the compiler version; the
    format version guards against a change in how the record is emitted.
    """
    h = hashlib.sha256()
    h.update(_CACHE_FORMAT_VERSION.encode())
    h.update(b"\0")
    h.update(typst.__version__.encode())
    h.update(b"\0")
    h.update(font_signature.encode())
    h.update(b"\0")
    h.update(preamble.encode("utf-8"))
    h.update(b"\0")
    h.update(image_signature.encode("utf-8"))
    h.update(b"\0")
    h.update(body.encode("utf-8"))
    return h.hexdigest()


class MeasureCache:
    """Persistent content-addressed store of isolated element sizes.

    Maps a :func:`_size_cache_key` to a measured ``(w, h)``, or to the reach
    of a text's ink past its box that :func:`measure_ink_edges` returns. A hit lets the
    measurer skip emitting that element's ``measure(...)`` record, and when no
    record is left to emit, the whole Typst query is skipped. The file is
    rewritten on interpreter exit with exactly the keys touched this run, so it
    stays scoped to the current deck instead of accumulating stale entries.
    """

    def __init__(self, path: str | Path = _CACHE_MEASURE_DB) -> None:
        self.path = Path(path)
        self._store = self._load()
        self._live: dict[str, tuple[float, float]] = {}
        atexit.register(self.save)

    def _load(self) -> dict[str, tuple[float, float]]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return {}
        return {key: (value[0], value[1]) for key, value in raw.items()}

    def get(self, key: str) -> tuple[float, float] | None:
        """Return the cached size for ``key``, promoting a hit into the live set."""
        if key in self._live:
            return self._live[key]
        value = self._store.get(key)
        if value is not None:
            self._live[key] = value
        return value

    def put(self, key: str, size: tuple[float, float]) -> None:
        """Record a freshly measured ``size`` for ``key``."""
        self._live[key] = (size[0], size[1])

    def save(self) -> None:
        """Write the keys touched this run, replacing the file atomically.

        The data is written to a temporary name of this process's own in the
        same directory and moved into place: builds sharing the directory
        each replace the whole file, and the file holds the keys of the last
        one to save.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {key: [w, h] for key, (w, h) in self._live.items()}
        partial = self.path.with_suffix(f".{os.getpid()}.partial.json")
        try:
            partial.write_text(json.dumps(data), encoding="utf-8")
            os.replace(partial, self.path)
        finally:
            partial.unlink(missing_ok=True)


_MEASURE_CACHE: MeasureCache | None = None


def _measure_cache() -> MeasureCache:
    """Return the process-wide measurement cache, loading it on first use."""
    global _MEASURE_CACHE
    if _MEASURE_CACHE is None:
        _MEASURE_CACHE = MeasureCache()
    return _MEASURE_CACHE


def measure_ink_edges(texts: list[Text]) -> dict[int, tuple[float, float]]:
    """Return how far the ink of each of ``texts`` reaches past its box, by ``id()``.

    The box of a text runs from the cap height of its first line to the
    baseline of its last. Each value is ``(above, below)`` in cm, before the
    text's own transforms: how far the ink rises above the box's top edge and
    how far it hangs below its bottom edge, negative for ink that stops short
    of the edge (a lowercase line, a formula with no ascender). Typst
    measures each text again with ``top-edge`` and ``bottom-edge`` set to its
    glyph bounds; the results share the size cache, and a fully cached call
    runs no query.
    """
    cache = _measure_cache()
    font_signature = _font_signature()
    preamble = _preamble()
    edges: dict[int, tuple[float, float]] = {}
    keys: dict[int, str] = {}
    records: list[str] = []
    for index, text in enumerate(texts):
        body = _bare(text, transforms=False)
        top = f'[#set text(top-edge: "bounds");{body}]'
        both = f'[#set text(top-edge: "bounds", bottom-edge: "bounds");{body}]'
        key = _size_cache_key(top + both, font_signature, preamble, "")
        cached = cache.get(key)
        if cached is not None:
            edges[id(text)] = cached
            continue
        keys[index] = key
        records.append(
            f"  #metadata((id: {index}, box: measure([{body}]).height/1cm, "
            f"top: measure({top}).height/1cm, "
            f"both: measure({both}).height/1cm))<bbox>"
        )
    if not records:
        return edges
    source = "\n".join(
        [preamble + "#set page(margin: 0cm)", "#context [", *records, "]", ""]
    )
    try:
        out = typst.query(
            source.encode("utf-8"),
            "<bbox>",
            field="value",
            ignore_system_fonts=True,
            font_paths=_font_paths(),
            root="/",
        )
    except RuntimeError as exc:
        raise TypstError(_format_typst_error(None, _typst_diagnostics(exc))) from None
    for record in json.loads(out):
        index = record["id"]
        reach = (record["top"] - record["box"], record["both"] - record["top"])
        edges[id(texts[index])] = reach
        cache.put(keys[index], reach)
    return edges


def needs_inline_x(elements: list[Element]) -> bool:
    """Return whether any of ``elements`` needs the inline-``x`` probe pass.

    A fixed element's bbox is a function of its stored position and
    isolated size, so the cheap size pass places it. An inline
    element's ``bbox.x`` is the flowed cursor position, recovered only
    by the probe pass. A :class:`Group` inherits the need from any of
    its members. Used to pick the measurement tier for a given request.
    """

    def needs(el: Element) -> bool:
        if el.placement == "inline":
            return True
        if isinstance(el, Group):
            return any(needs(c) for c in el.children if c.placement != "omitted")
        return False

    return any(needs(el) for el in elements)


class TypstMeasurer:
    """Backend measurer that fills ``_bbox`` over a list of root elements.

    The measurer is independent of slides and presentations: it is a
    pure function of the element tree rooted at each entry of ``roots``.
    Builds the source of an auxiliary Typst document in memory and runs
    ``typst query`` on it, with no file written. The auxiliary document
    contains up to two regions, both labeled ``<bbox>``:

    1. A ``#context [...]`` block with one ``#metadata((id, w, h))``
       per element whose isolated size is not already in the persistent
       :class:`MeasureCache`, used to recover that size. Sufficient to
       place every fixed element.
    2. The same ``#place`` tree the renderer would emit (with
       ``canvas=None``, so no centring or y-flip is applied), with
       ``here().position()`` probes injected before every inline
       child. The probes recover the inline cursor's user-coordinate
       ``x`` directly — the fixed ancestor's left edge lives at the
       same Typst x in the aux doc as it does in user coordinates, so
       the cursor x flows through unchanged. The ``y`` of an inline
       child is *not* read from the aux doc; instead it is computed as
       ``ancestor_top_y - h`` (the bottom edge under the convention
       that the inline body's top sits at the line top of the nearest
       fixed ancestor). Typst's ``here().y`` returns the cursor
       baseline rather than the line top, so it cannot be used. This
       region — the costly part — is emitted only when the request
       needs an inline element's flowed position (``with_inline_x``).

    A single ``typst query`` call returns both kinds of records; we
    tell them apart by which keys are present (``w``/``h`` vs ``x``).
    The aux document opens with ``#set page(margin: 0cm)`` — page
    width/height are intentionally left at Typst's default since
    neither ``measure(...)`` of isolated content nor inline cursor
    recovery depends on page size, but the margin must be zero so
    that ``#place(top + left, ...)`` (body-relative) and
    ``here().position()`` (page-absolute) share the same coordinate
    system.

    Parameters
    ----------
    roots : list[Element]
        Top-level elements to measure (together with their subtrees).

    Attributes
    ----------
    elements : dict[int, Element]
        Flat ``mid -> element`` map of every node reachable from
        ``roots``; rebuilt at the start of each ``measure``.
    sizes : dict[int, tuple[float, float]]
        ``mid -> (w, h)`` parsed from the typst-query output.
    xs : dict[int, float]
        ``mid -> x`` for inline elements (the flowed cursor x),
        parsed from the same output.
    """

    def __init__(self, roots: list[Element]) -> None:
        self.roots = roots
        self.elements: dict[int, Element] = {}
        self.sizes: dict[int, tuple[float, float]] = {}
        self.xs: dict[int, float] = {}

    def measure(self, with_inline_x: bool = True) -> None:
        """Run a measurement pass and assign ``_bbox`` on the reachable tree.

        The size records (region 1) place every fixed element. An element
        with an intrinsic size reports its own; every other one is
        served from the persistent :class:`MeasureCache` when its body
        was measured before, so only cache misses reach Typst. The body
        measured carries no rotation or scale of the element's own; the
        size they give it is worked out from the one measured. The
        ``#place`` tree with inline ``x`` probes (region 2) is emitted
        only when ``with_inline_x`` is set — it is the expensive part and
        is needed solely to give inline elements their flowed bbox. When
        it is skipped, inline nodes (and any :class:`Group` whose union
        depends on one) are left with ``_bbox = None`` so the next
        :meth:`get_bbox` re-runs with probes.

        Steps
        -----
        1. Walk every root and collect descendants into ``self.elements``.
        2. Resolve each isolated size from the element's own geometry or
           from the cache; emit the auxiliary source only for the missed
           sizes (plus the probe tree when ``with_inline_x``).
        3. Run ``typst query`` when anything was emitted, split the output
           into ``sizes`` / ``xs``, and record the missed sizes.
        4. Walk every root again to assign each element's bbox,
           threading the y of the nearest fixed ancestor.
        """
        self.elements.clear()
        self.sizes.clear()
        self.xs.clear()
        for el in self.roots:
            self._collect(el)

        fonts = {el.font for el in self.elements.values() if isinstance(el, Text)}
        fonts.add(config.get("math.font"))
        inline_code_font = config.get("code.inline.font")
        if inline_code_font is not None:
            fonts.add(inline_code_font)
        _assert_fonts_available(fonts)

        # An element with an intrinsic size takes it from its own geometry.
        # Every other isolated size is served from the persistent cache; only
        # elements that miss need a `measure(...)` record. An element with an
        # empty body (a Group, whose bbox is the union of its children)
        # measures to zero without a query and is not cached.
        cache = _measure_cache()
        font_signature = _font_signature()
        preamble = _preamble()
        bodies: dict[int, str] = {}
        keys: dict[int, str] = {}
        pending: list[int] = []
        for mid, el in self.elements.items():
            if el._intrinsic_size:
                self.sizes[mid] = (el.get_width(), el.get_height())
                continue
            body = _bare(el, transforms=False)
            if not body:
                self.sizes[mid] = (0.0, 0.0)
                continue
            key = _size_cache_key(
                body, font_signature, preamble, _image_signature(el)
            )
            keys[mid] = key
            cached = cache.get(key)
            if cached is not None:
                self.sizes[mid] = _transformed_size(el, *cached)
            else:
                bodies[mid] = body
                pending.append(mid)

        lines = [preamble + "#set page(margin: 0cm)", ""]
        if pending:
            # One metadata record per cache-miss element, asking Typst for its
            # isolated (w, h) via `measure(...)`. Wrapped once in `#context
            # [...]` so the call is valid in template scope.
            lines.append("#context [")
            for mid in pending:
                c = "[" + bodies[mid] + "]"
                lines.append(
                    f"  #metadata((id: {mid}, "
                    f"w: measure({c}).width/1cm, "
                    f"h: measure({c}).height/1cm))<bbox>"
                )
            lines.append("]")
        if with_inline_x:
            # Mirror the real render so `here().position()` probes see the
            # actual layout flow; fixed roots become `#place` blocks.
            for el in self.roots:
                if el.placement != "fixed":
                    continue
                lines.extend(line for _, line in _render_placed(el, self._render_node))

        # The query is needed only for missed sizes or for the inline-x probes;
        # a fully cached size-only pass spawns no Typst process.
        if pending or with_inline_x:
            # Demux the records by which keys they carry. Size and x
            # records share the same `<bbox>` label because typst-query is
            # invoked once per measurement pass.
            for e in self._query("\n".join(lines) + "\n"):
                if "w" in e:
                    mid = e["id"]
                    size = (e["w"], e["h"])
                    self.sizes[mid] = _transformed_size(self.elements[mid], *size)
                    cache.put(keys[mid], size)
                else:
                    self.xs[e["id"]] = e["x"]

        # Inline-at-root is unusual but tolerated: ancestor_top_y=0 by
        # convention, so the inline root's bbox.y collapses to `-h`.
        # Fixed roots recompute their own y from `_pos` and anchor
        # inside `_assign`, so the seed only matters for the inline case.
        for el in self.roots:
            if el.placement == "omitted":
                continue
            self._assign(el, ancestor_top_y=0.0)

    def _query(self, source: str) -> list[dict[str, Any]]:
        """Query the auxiliary document ``source`` for ``<bbox>`` records via typst-py.

        Runs in-process against the bundled Typst compiler with system fonts
        ignored and ``_font_paths()`` on the font path. ``root="/"`` lets the
        absolute file paths emitted by ``_typst_file_path`` resolve to the
        filesystem.
        """
        try:
            out = typst.query(
                source.encode("utf-8"),
                "<bbox>",
                field="value",
                ignore_system_fonts=True,
                font_paths=_font_paths(),
                root="/",
            )
        except RuntimeError as exc:
            culprit = self._isolate_measure_culprit()
            raise TypstError(
                _format_typst_error(culprit, _typst_diagnostics(exc))
            ) from None
        return json.loads(out)

    def _isolate_measure_culprit(self) -> str | None:
        """Return the first element's markup that fails to measure on its own.

        Runs on the measurement error path: measures each collected element's
        bare markup in isolation and returns the one Typst rejects, or ``None``
        when no single element reproduces the failure.
        """
        for el in self.elements.values():
            bare = _bare(el)
            if not bare:
                continue
            probe = (
                _preamble()
                + "#set page(margin: 0cm)\n"
                + f"#context [ #metadata(measure([{bare}]).width/1cm)<bbox> ]\n"
            )
            try:
                typst.query(
                    probe.encode("utf-8"),
                    "<bbox>",
                    field="value",
                    ignore_system_fonts=True,
                    font_paths=_font_paths(),
                    root="/",
                )
            except RuntimeError:
                return bare
        return None

    def _collect(self, el: Element) -> None:
        """Register ``el`` and its subtree into ``self.elements``.

        Omitted subtrees are pruned: they don't produce metadata
        records and don't get a bbox.
        """
        if el.placement == "omitted":
            return
        self.elements[el._mid] = el
        # A math run is measured as one equation; its fragment children are
        # reveal markers carried inside that equation, not standalone nodes.
        if isinstance(el, Text) and el.is_math_run:
            return
        for c in el.children:
            self._collect(c)

    def _render_node(self, el: Element, placeholder: bool) -> str:
        """Like :meth:`TypstRenderer._render_node` but injects x-probes.

        Each inline child is preceded by an ``x`` probe so Typst can
        report its flowed cursor x. Fixed children are rendered as
        placeholders (the visible copy is emitted at the top level by
        ``_render_placed``).
        """
        if isinstance(el, Text):
            if el.is_math_run:
                inner = _math_run_markup(el)
            elif el.children:
                inner = self._render_children_with_probes(el)
            else:
                inner = _leaf_text_markup(el)
            inner = _wrap_text_attrs(el, inner)
            if el.max_width is not None:
                # Width comes from the probe-free body; probes are
                # zero-width and must not leak into the measurement.
                # Alignment shifts where inline-x probes land, so it wraps
                # the probe-carrying render body to match the renderer.
                inner = _wrap_max_width(
                    _bare(el),
                    _wrap_line_gap(_wrap_align(inner, el.get_text_align()), el.line_gap),
                    el.max_width,
                )
        elif isinstance(el, Group):
            inner = self._render_children_with_probes(el)
        else:
            inner = _leaf_markup(el) or ""
        inner = _wrap_move(el, _wrap_transforms(el, inner))
        if el.hidden or placeholder:
            inner = f"#hide[{inner}]"
        return inner

    def _render_children_with_probes(self, el: Element) -> str:
        """Render ``el.children`` injecting x-probes before inline ones.

        Shared by the :class:`Text`-composite and :class:`Group`
        branches: omitted children are pruned, fixed children are
        rendered as placeholders (their visible copy lives in their
        own top-level ``#place``), and inline children get an x-probe
        so the measurer can recover their flowed cursor x.
        """
        parts = []
        for c in el.children:
            if c.placement == "omitted":
                continue
            c_fixed = c.placement == "fixed"
            rendered = self._render_node(c, placeholder=c_fixed)
            if not c_fixed:
                rendered = self._x_marker(c._mid) + rendered
            parts.append(rendered)
        return "".join(parts)

    @staticmethod
    def _x_marker(mid: int) -> str:
        """Return the Typst snippet that records ``here().position().x`` for ``mid``."""
        return (
            "#context { let p = here().position(); "
            f"[#metadata((id: {mid}, x: p.x/1cm))<bbox>] "
            "}"
        )

    def _assign(self, el: Element, ancestor_top_y: float) -> None:
        """Write ``el._bbox`` and recurse, threading the fixed-ancestor top y.

        Convention: bbox is always ``(x, y, w, h)`` with ``(x, y)`` the
        geometric **centre** in slide coordinates (y-up) and ``w``,
        ``h`` positive extents. The four edges are derived as
        ``left = x - w/2``, ``right = x + w/2``, ``bottom = y - h/2``,
        ``top = y + h/2``. For *fixed* elements the body is rendered
        so its ``_anchor`` point lands at ``_pos``, which means the
        centre offsets from ``_pos`` by ``((0.5 - h_mul) * w,
        (0.5 - v_mul) * h)`` where ``(h_mul, v_mul)`` are the anchor's
        offset multipliers. For *inline* elements ``bbox.x`` is the
        flowed cursor x (recovered via the ``here().position()`` probe)
        shifted by ``+ w/2`` to the centre; ``bbox.y`` is
        ``ancestor_top_y - h/2`` under the convention that the inline
        body's top sits at the line top of the nearest fixed ancestor.
        An inline element's :attr:`offset`, drawn as an in-place
        ``#move``, adds to both; the probes of its inline descendants sit
        inside that ``#move`` and read its x already.
        Typst's ``here().y`` returns the cursor baseline rather than
        the line top, so it cannot be used directly; the line-top y is
        threaded down via ``ancestor_top_y`` instead. This is what
        makes ``move_to`` of an inline element to its own measured
        anchor point a visual no-op: re-emitting it via the same
        ``#place`` formula overlaps the inline rendering.
        :class:`Group` is special: its bbox is computed *after* the
        children are assigned, as the union of their bboxes; its own
        ``_pos`` has no rendered body to anchor.

        A sizes-only pass (no inline ``x`` records) cannot place inline
        elements: such a node is left with ``_bbox = None``, and a
        :class:`Group` whose union would include one is left ``None``
        too rather than caching a partial union. The next
        :meth:`get_bbox` then re-measures with probes.
        """
        w, h = self.sizes.get(el._mid, (0.0, 0.0))
        if el.placement == "fixed":
            h_mul, v_mul = anchor_offsets(el._anchor)
            cx = el._pos.x + (0.5 - h_mul) * w
            cy = el._pos.y + (0.5 - v_mul) * h
            child_top_y = cy + h / 2
        else:
            cx = self.xs.get(el._mid, 0.0) + w / 2 + el.offset.x
            cy = ancestor_top_y - h / 2 + el.offset.y
            child_top_y = ancestor_top_y + el.offset.y
        children = [] if isinstance(el, Text) and el.is_math_run else el.children
        for c in children:
            if c.placement == "omitted":
                continue
            self._assign(c, child_top_y)
        if isinstance(el, Group):
            members = [c for c in el.children if c.placement != "omitted"]
            if not members:
                el._bbox = (cx, cy, 0.0, 0.0)
            elif all(c._bbox is not None for c in members):
                # Every member is assigned, so the union reads the caches
                # and never re-enters measurement.
                el._bbox = union_bbox(members)
        elif el.placement == "fixed" or el._mid in self.xs:
            el._bbox = (cx, cy, w, h)
