"""Typst renderer: builds the document source of the slides and compiles it to a file."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING, Iterable

import typst

from ...elements.group import Group
from ...elements.shapes import Curve
from ...elements.text import Text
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
        of its size.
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

        The document source is built in memory and handed to the bundled
        Typst compiler; no intermediate ``.typ`` is written. Consecutive
        pages are separated by ``#pagebreak()``. A placement that occurs more
        than once in the document is bound once with ``#let`` after the page
        setup, and each occurrence references the binding: Typst parses and
        evaluates it once. The curve bindings of :meth:`render_snapshots`
        precede the placement bindings. The suffix of ``path`` picks the
        output format (``.pdf``, ``.png``, ``.svg``) and ``ppi`` sets the
        resolution of a raster one, defaulting to the compiler's.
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
        source = preamble + definitions + "\n" + body + "\n"
        try:
            typst.compile(
                source.encode("utf-8"),
                output=str(path),
                root="/",
                font_paths=_font_paths(),
                ignore_system_fonts=True,
                ppi=ppi,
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
        """Return the body of a shape, image or spacer leaf.

        A hidden curve is an empty box of its size; a drawn one references
        the ``#let`` binding of its markup, created on first use.
        """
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
