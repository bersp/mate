"""Typst renderer: builds the document source of the slides and compiles it."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING, Iterable

import typst

from ...elements.group import Group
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
    _render_placed,
    _typst_diagnostics,
    _user_preamble,
    _wrap_align,
    _wrap_line_gap,
    _wrap_max_width,
    _wrap_text_attrs,
    _wrap_transforms,
)

if TYPE_CHECKING:
    from ...core.element import Element
    from .svg import SvgDeck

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
        :meth:`_leaf_body`).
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
        return pages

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

    def compile_svg_deck(
        self, pages: list[list[str]], canvas: tuple[float, float]
    ) -> SvgDeck:
        """Compile ``pages`` of placements to SVG in memory, ready for a web page.

        The document source is the one :meth:`compile_document` compiles. Each
        drawn video carries a slot for the player of its source, the deck's
        ``videos`` lists the sources of the videos drawn on some page, and
        the definitions every page shares are stored once (see
        :func:`~mate.backends.typst.svg.svg_deck`).
        """
        from .svg import svg_deck

        compiled = self._compile(pages, canvas, format="svg")
        if isinstance(compiled, bytes):
            compiled = [compiled]
        return svg_deck(
            [page.decode("utf-8") for page in compiled], list(self._video_indices)
        )

    def _document_source(
        self, pages: list[list[str]], canvas: tuple[float, float]
    ) -> tuple[str, str]:
        """Return the document source of ``pages`` and its preamble.

        Consecutive pages are separated by ``#pagebreak()``. A placement that
        occurs more than once in the document is bound once with ``#let``
        after the page setup, and each occurrence references the binding:
        Typst parses and evaluates it once. The curve bindings of
        :meth:`render_snapshots` precede the placement bindings. The preamble
        is the user preamble, the page setup and the curve bindings.
        """
        width, height = canvas
        preamble = (
            _user_preamble()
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
        body = "\n#pagebreak()\n".join(
            "\n".join(f"#{bindings[line]}" if line in bindings else line for line in page)
            for page in pages
        )
        return preamble + definitions + "\n" + body + "\n", preamble

    def _compile(
        self, pages: list[list[str]], canvas: tuple[float, float], **options
    ) -> bytes | list[bytes] | None:
        """Compile the document source of ``pages`` with the compiler ``options``.

        Returns what the compiler returns. A rejected document raises
        :class:`TypstError` naming the first page that fails on its own.
        """
        source, preamble = self._document_source(pages, canvas)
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
        their own top-level ``#place`` block.
        """
        hidden = el.hidden or placeholder or id(el) in self._hidden_now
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
        inner = _wrap_transforms(el, inner)
        if hidden:
            inner = f"#hide[{inner}]"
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
