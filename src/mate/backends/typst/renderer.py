"""Typst renderer: builds the document source of the slides and compiles it."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING, Iterable

import typst

from ...core.animation import AnimatedPiece, AnimationSamples, PageAnimation
from ...core.element import anchor_offsets
from ...core.vec import Vec
from ...elements.group import Group
from ...elements.picture import Picture
from ...elements.shapes import Curve
from ...elements.text import Text
from ...elements.video import Video, VideoSource
from .markup import (
    TypstError,
    _curve_markup,
    _curve_space_markup,
    _font_paths,
    _format_typst_error,
    _leaf_markup,
    _leaf_text_markup,
    _math_run_markup,
    _place_line,
    _placed_body,
    _placed_nodes,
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
    from .svg import SvgDeck

# Points per centimetre: the unit Typst writes SVG coordinates in.
_POINTS_PER_CM = 72 / 2.54


def _animation_label(label: int) -> str:
    """Return the Typst label that marks animated piece ``label``."""
    return f"<mate-animation-{label}>"


def _body_centers(nodes: list[Element]) -> list[Vec]:
    """Return the centre of each of ``nodes``, states of one placed node that
    draw the same body at their own rotation and scale.

    A state anchored at its centre is centred on its position. The others
    are centred by the size of the box their rotated and scaled body fills,
    worked out from the size of the body with neither, which is measured
    once, on the last state.
    """
    if all(node._anchor == "center" for node in nodes):
        return [node._pos for node in nodes]
    probe = nodes[-1]
    angle, scale_factor = probe.angle, probe.scale_factor
    probe.angle, probe.scale_factor = 0.0, 1.0
    probe._invalidate_tree()
    _, _, width, height = probe.get_bbox()
    probe.angle, probe.scale_factor = angle, scale_factor
    probe._invalidate_tree()
    centers = []
    for node in nodes:
        box_width, box_height = _transformed_size(node, width, height)
        h_mul, v_mul = anchor_offsets(node._anchor)
        centers.append(
            node._pos - Vec((h_mul - 0.5) * box_width, (v_mul - 0.5) * box_height)
        )
    return centers


def _factor_out_opacity(el: Element, opacity: float) -> None:
    """Divide ``opacity`` out of ``el`` and of the nodes drawn inside its body.

    The body then draws as it does at opacity ``1``, each inner node keeping
    its opacity relative to ``el``'s. A fixed child draws in a block of its
    own and is left alone.
    """
    if el.opacity is not None:
        el.opacity = el.opacity / opacity if opacity > 0 else None
    for child in el.children:
        if child.placement != "fixed":
            _factor_out_opacity(child, opacity)


# The file suffixes `compile_document` writes, each naming its output format.
# The compiler reads a suffix case-sensitively and writes PDF for any other.
DOCUMENT_SUFFIXES = (".pdf", ".png", ".svg")


def check_output_suffix(path: Path, suffixes: tuple[str, ...], writer: str) -> None:
    """Raise :class:`ValueError` when the suffix of ``path`` is not in ``suffixes``.

    The message names ``writer``, the method writing ``path``, and lists
    ``suffixes``.
    """
    if path.suffix not in suffixes:
        raise ValueError(
            f"{writer}: cannot write {str(path)!r}: its suffix names the output "
            f"format and is not one of {', '.join(suffixes)} (in lowercase)."
        )


def _isolate_compile_culprit(fragments: list[str], preamble: str) -> str | None:
    """Return the first slide fragment that fails to compile on its own.

    Runs on the render error path: compiles each fragment under ``preamble``
    in isolation and returns the one Typst rejects, or ``None`` when no single
    fragment reproduces the failure.
    """
    for fragment in fragments:
        try:
            typst.compile(
                (preamble + "\n" + fragment + "\n").encode("utf-8"),
                root="/",
                font_paths=_font_paths(),
                ignore_system_fonts=True,
            )
        except RuntimeError:
            return fragment
    return None


class TypstRenderer:
    """Backend writer that emits the final Typst source for compilation.

    Knows nothing about measurement: it only places elements via
    ``#place`` and styles them via ``#text(fill:)`` / ``#hide``.
    """

    _hidden_now: set[int] = frozenset()
    _leaf_markups: dict[tuple[int, bool], str] = {}

    def __init__(self) -> None:
        # Markup of each distinct drawn curve -> name of its `#let` binding.
        self._curve_bindings: dict[str, str] = {}
        # Source of each distinct drawn video -> the `K` of its `<mate-video-K>`
        # label, numbered in order of first use.
        self._video_indices: dict[VideoSource, int] = {}
        # `id()` of each animated node of the slide being rendered -> the `K`
        # of its `<mate-animation-K>` label.
        self._animation_labels: dict[int, int] = {}
        self._animation_label_count: int = 0

    def render_snapshots(
        self,
        states: Iterable[tuple[list[Element], set[int]]],
        canvas: tuple[float, float],
    ) -> list[list[str]]:
        """Render each ``(elements, hidden_ids)`` state to the placements of one page.

        Each page lists the ``#place`` blocks of its fixed root ``elements``;
        top-level elements with ``placement != "fixed"`` are skipped (their
        semantics is "do not draw at the slide root"). Nodes whose ``id()`` is
        in ``hidden_ids`` are drawn with ``#hide``, which keeps their layout
        space without drawing them. Placements are listed in order of their
        element's ``z_order``, ties keeping the order the elements were added in.
        A page carries no page preamble or pagebreak; those belong to the
        document. The markup of each shape, image or spacer is built once per
        call and reused on every page that draws it. A drawn curve is a
        reference to a document-wide ``#let`` binding of its markup, shared
        by every curve with the same markup; a hidden curve is an empty box
        of its size. A drawn video carries the label of its source (see
        :meth:`_leaf_body`). A node :meth:`render_animations` labelled is drawn
        inside a block carrying that label; the labels are dropped when the
        call returns.
        """
        self._leaf_markups = {}
        pages: list[list[str]] = []
        for elements, hidden_ids in states:
            self._hidden_now = hidden_ids
            placed: list[tuple[float, str]] = []
            for el in elements:
                if el.placement != "fixed":
                    continue
                placed.extend(_render_placed(el, self._render_node, canvas))
            placed.sort(key=lambda item: item[0])
            pages.append([line for _, line in placed])
        self._leaf_markups = {}
        self._animation_labels = {}
        return pages

    def render_animations(
        self,
        animations: list[AnimationSamples],
        states: list[tuple[list[Element], set[int]]],
        canvas: tuple[float, float],
    ) -> dict[int, PageAnimation]:
        """Render the sampled ``animations`` of a slide, by the reveal step each plays on.

        ``states`` are the slide's ``(elements, hidden_ids)`` per reveal step.
        Each placed node of a sampled root that moves or changes over its
        samples becomes an :class:`~mate.core.animation.AnimatedPiece`, and
        its node in the final state is given a label for the
        :meth:`render_snapshots` call that follows. A node drawn with the
        same body at every sample, its own rotation and scale aside, plays as
        offsets, rotations and scales from the page's own drawing, with one
        frame of the body when the page draws it at an opacity other than 1.
        Any other node gets a frame per distinct placement. A frame draws the body with the node's opacity divided
        out; the opacity plays apart, per sample. A node the final state does
        not place is left out.
        """
        by_step: dict[int, list[AnimationSamples]] = {}
        for samples in animations:
            by_step.setdefault(samples.step, []).append(samples)
        rendered: dict[int, PageAnimation] = {}
        self._leaf_markups = {}
        for step, group in by_step.items():
            self._hidden_now = states[step][1]
            pieces: list[AnimatedPiece] = []
            # Placement of each frame -> its index.
            frame_lines: dict[str, int] = {}
            for samples in group:
                pieces.extend(self._animated_pieces(samples, canvas, frame_lines))
            if pieces:
                rendered[step] = PageAnimation(group[0].duration, pieces, list(frame_lines))
        self._leaf_markups = {}
        return rendered

    def _animated_pieces(
        self,
        samples: AnimationSamples,
        canvas: tuple[float, float],
        frame_lines: dict[str, int],
    ) -> list[AnimatedPiece]:
        """Return the pieces of one sampled root, adding their frames to ``frame_lines``."""
        count = len(samples.samples)
        # Key of each placed node -> its (node, body, opacity) per sample,
        # `None` where the sample does not place it. The body is the one the
        # node draws with no rotation or scale of its own.
        states: dict[int, list[tuple[Element, str, float] | None]] = {}
        for index, (root, mapping) in enumerate(samples.samples):
            if root.placement != "fixed":
                continue
            keys = {id(node): key for key, node in mapping.items()}
            # A group has no body of its own: its pieces are its descendants.
            nodes = [node for node in _placed_nodes(root) if not isinstance(node, Group)]
            opacities = [1.0 if node.opacity is None else node.opacity for node in nodes]
            for node, opacity in zip(nodes, opacities):
                _factor_out_opacity(node, opacity)
            for node, opacity in zip(nodes, opacities):
                angle, scale_factor = node.angle, node.scale_factor
                node.angle, node.scale_factor = 0.0, 1.0
                body = _placed_body(node, self._render_node)
                node.angle, node.scale_factor = angle, scale_factor
                states.setdefault(keys[id(node)], [None] * count)[index] = (
                    node,
                    body,
                    opacity,
                )
        pieces: list[AnimatedPiece] = []
        for key, piece_states in states.items():
            last = piece_states[-1]
            if last is None:
                continue
            last_node, last_body, last_opacity = last
            opacities = [0.0 if state is None else state[2] for state in piece_states]
            is_one_body = all(
                state is not None and state[1] == last_body for state in piece_states
            )
            label = self._animation_label_count
            offsets: list[tuple[float, float]] | None = None
            angles: list[float] | None = None
            scales: list[float] | None = None
            center: tuple[float, float] | None = None
            frames: list[int | None] | None = None

            def frame(node: Element, body: str) -> int:
                body = _wrap_transforms(node, body)
                line = _place_line(node, f"#block[{body}]{_animation_label(label)}", canvas)
                return frame_lines.setdefault(line, len(frame_lines))

            if is_one_body:
                nodes = [state[0] for state in piece_states]
                centers = _body_centers(nodes)
                last_center = centers[-1]
                offsets = [
                    (
                        (point.x - last_center.x) * _POINTS_PER_CM,
                        (last_center.y - point.y) * _POINTS_PER_CM,
                    )
                    for point in centers
                ]
                turns = [(node.angle, node.scale_factor) for node in nodes]
                is_still = len(set(turns)) == 1
                if is_still and len(set(offsets)) == 1 and len(set(opacities)) == 1:
                    continue
                if not is_still:
                    angles = [angle - last_node.angle for angle, _ in turns]
                    scales = [factor / last_node.scale_factor for _, factor in turns]
                    center = (
                        (last_center.x + canvas[0] / 2) * _POINTS_PER_CM,
                        (canvas[1] / 2 - last_center.y) * _POINTS_PER_CM,
                    )
                if last_opacity != 1:
                    frames = [frame(last_node, last_body)] * count
            else:
                frames = [
                    None if state is None else frame(state[0], state[1])
                    for state in piece_states
                ]
            self._animation_label_count += 1
            self._animation_labels[id(samples.final[key])] = label
            pieces.append(
                AnimatedPiece(label, opacities, offsets, angles, scales, center, frames)
            )
        return pieces

    def compile_document(
        self,
        pages: list[list[str]],
        canvas: tuple[float, float],
        path: str | Path,
        ppi: float | None = None,
    ) -> None:
        """Assemble ``pages`` of placements and compile them to a file at ``path``.

        The document source is the one :meth:`_document_source` builds, handed
        in memory to the bundled Typst compiler; no intermediate ``.typ`` is
        written. The suffix of ``path`` picks the output format, one of
        :data:`DOCUMENT_SUFFIXES`, and ``ppi`` sets the resolution of a
        ``.png``, defaulting to the compiler's.
        """
        self._compile(pages, canvas, output=str(path), ppi=ppi)

    def compile_sheet(
        self,
        pages: list[list[str]],
        canvas: tuple[float, float],
        path: str | Path,
    ) -> None:
        """Compile ``pages`` of placements into one ``.png`` at ``path``.

        The image holds the pages in reading order, in rows of three on gray,
        each 640 pixels wide.
        """
        width, _ = canvas
        self._compile(
            pages,
            canvas,
            columns=3,
            output=str(path),
            ppi=640 * 2.54 / width,
        )

    def compile_svg_deck(
        self,
        pages: list[list[str]],
        canvas: tuple[float, float],
        animations: list[PageAnimation | None],
    ) -> SvgDeck:
        """Compile ``pages`` of placements to SVG in memory, ready for a web page.

        The document source is the one :meth:`compile_document` compiles,
        followed by one page per frame of ``animations``, which holds the
        animation of each page or ``None``. Each drawn video carries a slot
        for the player of its source, the deck's ``videos`` lists the sources
        of the videos drawn on some page, its ``animations`` are the ones the
        pages play, and the definitions every page shares are stored once
        (see :func:`~mate.backends.typst.svg.svg_deck`).
        """
        from .svg import svg_deck

        frame_pages = [
            [line]
            for animation in animations
            if animation is not None
            for line in animation.frame_lines
        ]
        compiled = self._compile(pages + frame_pages, canvas, format="svg")
        if isinstance(compiled, bytes):
            compiled = [compiled]
        return svg_deck(
            [page.decode("utf-8") for page in compiled],
            list(self._video_indices),
            animations,
        )

    def _document_source(
        self,
        pages: list[list[str]],
        canvas: tuple[float, float],
        columns: int | None = None,
    ) -> tuple[str, str]:
        """Return the document source of ``pages`` and its preamble.

        Consecutive pages are separated by ``#pagebreak()``; with ``columns``,
        they are the cells of a grid of that many columns on a single page. A
        placement that occurs more than once in the document is bound once with
        ``#let`` after the page setup, and each occurrence references the
        binding: Typst parses and evaluates it once. The curve bindings of
        :meth:`render_snapshots` precede the placement bindings. The preamble
        is :func:`_preamble`, the page setup and the curve bindings.
        """
        width, height = canvas
        preamble = (
            _preamble()
            + f"#set page(width: {width}cm, height: {height}cm, margin: 0cm)\n"
            + "".join(
                f"#let {name} = [{markup}]\n" for markup, name in self._curve_bindings.items()
            )
        )
        occurrences = Counter(line for page in pages for line in page)
        bindings: dict[str, str] = {}
        for line, count in occurrences.items():
            if count > 1:
                bindings[line] = f"__placement_{len(bindings)}"
        definitions = "".join(f"#let {name} = [{line}]\n" for line, name in bindings.items())
        bodies = [
            "\n".join(f"#{bindings[line]}" if line in bindings else line for line in page)
            for page in pages
        ]
        if columns is None:
            body = "\n#pagebreak()\n".join(bodies)
        else:
            gap = width / 50
            sheet_width = columns * width + (columns + 1) * gap
            cells = "".join(
                f"box(width: {width}cm, height: {height}cm, fill: white, clip: true)"
                f"[{page_body}\n],\n"
                for page_body in bodies
            )
            body = (
                f"#set page(width: {sheet_width}cm, height: auto, margin: {gap}cm, "
                f"fill: luma(60%))\n"
                f"#grid(columns: {columns}, gutter: {gap}cm,\n{cells})"
            )
        return preamble + definitions + "\n" + body + "\n", preamble

    def _compile(
        self,
        pages: list[list[str]],
        canvas: tuple[float, float],
        columns: int | None = None,
        **options,
    ) -> bytes | list[bytes] | None:
        """Compile the document source of ``pages`` with the compiler ``options``.

        ``columns`` is the one :meth:`_document_source` takes. Returns what the
        compiler returns. A rejected document raises :class:`TypstError` naming
        the first page that fails on its own.
        """
        source, preamble = self._document_source(pages, canvas, columns)
        try:
            return typst.compile(
                source.encode("utf-8"),
                root="/",
                font_paths=_font_paths(),
                ignore_system_fonts=True,
                **options,
            )
        except RuntimeError as exc:
            culprit = _isolate_compile_culprit(["\n".join(page) for page in pages], preamble)
            raise TypstError(
                _format_typst_error(culprit, _typst_diagnostics(exc))
            ) from None

    def _render_node(self, el: Element, placeholder: bool) -> str:
        """Render an element body (no ``#place`` wrapper).

        ``placeholder=True`` wraps the body in ``#hide[...]`` so the
        element still occupies space for layout purposes but is not
        drawn — used for fixed children whose visible copy lives in
        their own top-level ``#place`` block. A picture at opacity ``0`` is
        hidden, and one at an opacity between ``0`` and ``1`` raises
        :class:`ValueError`. The body of a node carrying an animation label
        sits in a ``#block`` with that label.
        """
        hidden = el.hidden or placeholder or id(el) in self._hidden_now
        if isinstance(el, Picture) and el.opacity is not None and el.opacity != 1:
            if el.opacity != 0:
                raise ValueError(
                    f"{type(el).__name__} {el.path!r} has opacity {el.opacity}: a "
                    "picture is drawn at opacity 0 or 1, and at the ones between "
                    "only while an animation plays."
                )
            hidden = True
        if isinstance(el, Text):
            if el.is_math_run:
                inner = _math_run_markup(el, self._hidden_now)
            elif el.children:
                inner = self._render_children(el)
            else:
                inner = _leaf_text_markup(el)
            inner = _wrap_text_attrs(el, inner)
            if el.max_width is not None:
                inner = _wrap_max_width(
                    inner,
                    _wrap_line_gap(_wrap_align(inner, el.get_text_align()), el.line_gap),
                    el.max_width,
                )
        elif isinstance(el, Group):
            inner = self._render_children(el)
        else:
            key = (id(el), hidden)
            if key not in self._leaf_markups:
                self._leaf_markups[key] = self._leaf_body(el, hidden)
            inner = self._leaf_markups[key]
        inner = _wrap_move(el, _wrap_transforms(el, inner))
        if hidden:
            inner = f"#hide[{inner}]"
        if not placeholder and id(el) in self._animation_labels:
            inner = f"#block[{inner}]{_animation_label(self._animation_labels[id(el)])}"
        return inner

    def _leaf_body(self, el: Element, hidden: bool) -> str:
        """Return the body of a shape, image, video or spacer leaf.

        A hidden curve is an empty box of its size; a drawn one references
        the ``#let`` binding of its markup, created on first use. A drawn
        video is its body labelled ``<mate-video-K>``, ``K`` numbering its
        source in order of first use over the renderer's lifetime, videos
        with equal sources sharing it. A hidden video is its body unlabelled.
        """
        if isinstance(el, Video) and not hidden:
            source = el.get_source()
            index = self._video_indices.setdefault(source, len(self._video_indices))
            return f"{_leaf_markup(el)}<mate-video-{index}>"
        if not isinstance(el, Curve):
            return _leaf_markup(el) or ""
        if hidden:
            return _curve_space_markup(el)
        markup = _curve_markup(el)
        if markup not in self._curve_bindings:
            self._curve_bindings[markup] = f"__curve_{len(self._curve_bindings)}"
        return f"#{self._curve_bindings[markup]}"

    def _render_children(self, el: Element) -> str:
        """Render ``el.children``: omitted ones pruned, fixed ones as placeholders.

        A fixed child's visible copy lives in its own top-level ``#place``,
        so the one rendered here only holds its space.
        """
        return "".join(
            self._render_node(c, placeholder=c.placement == "fixed")
            for c in el.children
            if c.placement != "omitted"
        )
