"""Translation of elements into Typst markup, plus the font paths, preamble
and :class:`TypstError` every Typst compile and query uses."""

from __future__ import annotations

import math
import re
import string
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Callable

import numpy as np

from ...config import config
from ...core.element import anchor_offsets
from ...core.gradient import Gradient
from ...elements.group import Group
from ...elements.image import Image
from ...elements.shapes import (
    Circle,
    Close,
    CubicTo,
    Curve,
    Ellipse,
    Line,
    LineTo,
    MoveTo,
    Polygon,
    QuadTo,
    Rectangle,
)
from ...elements.spacing import HSpace, VSpace
from ...elements.text import Text
from ...elements.video import Video
from ...parser.ir import Bold, Code, Italic, LineBreak, Math, TextRun
from ...parser.markup import parse_markup

if TYPE_CHECKING:
    from ...core.drawable import Drawable
    from ...core.element import Element
    from ...parser.ir import Inline


class TypstError(RuntimeError):
    """The Typst compiler rejected generated markup.

    Carries the offending markup snippet (when one could be isolated) and the
    de-duplicated compiler diagnostics.
    """


def _typst_diagnostics(exc: Exception) -> str:
    """Return a typst-py error's diagnostics, de-duplicated, preserving order.

    The binding raises with ``failed to compile document: <diag>, <diag>, ...``
    that repeats the same diagnostic once per occurrence in the generated
    source. Strip the prefix and drop repeats.
    """
    message = str(exc)
    prefix = "failed to compile document: "
    body = message[len(prefix) :] if message.startswith(prefix) else message
    seen: list[str] = []
    for diagnostic in body.split(", "):
        if diagnostic not in seen:
            seen.append(diagnostic)
    return ", ".join(seen)


def _format_typst_error(markup: str | None, diagnostics: str) -> str:
    """Build the message for a :class:`TypstError` from the culprit and error."""
    if markup is None:
        return f"Typst rejected the generated markup.\nTypst error: {diagnostics}"
    return f"Typst rejected this markup:\n\n{markup}\n\nTypst error: {diagnostics}"


# Font families bundled with the package, one directory per family, named as the
# family without its spaces.
_FONTS_DIR = Path(__file__).resolve().parent.parent.parent / "fonts"


@cache
def _bundled_font_directories() -> dict[str, str]:
    """Return the path of each directory of ``fonts/`` by its lowercase name."""
    return {
        entry.name.lower(): str(entry)
        for entry in _FONTS_DIR.iterdir()
        if entry.is_dir()
    }


def _bundled_font_directory(family: str) -> str | None:
    """Return the directory of ``fonts/`` holding ``family``, ``None`` for a
    family that is not bundled. The case is ignored, as in Typst's lookup."""
    return _bundled_font_directories().get(family.replace(" ", "").lower())


def _font_paths() -> list[str]:
    """Font directories handed to Typst: the one of each family in
    ``config.fonts``, then every extra directory in ``config.font_paths``."""
    bundled = dict.fromkeys(_bundled_font_directory(name) for name in config.fonts)
    return [*bundled, *config.font_paths]


def _preamble() -> str:
    """Return the block at the top of every measure and render document,
    ahead of the page setup.

    ``__top_left`` is the alignment every ``place`` takes: the name ``top``
    written inside a ``#context`` replaces the math symbol ``top`` in all the
    content of that context. The rest is a set rule giving all text lining
    figures, a show rule that keeps an inline equation on one line, a show
    rule setting every equation in the ``math.font`` config value, the show
    rule of :func:`_inline_code_font_rule`, then the ``typst.preamble`` config
    value, whose imports and definitions are visible to all markup and whose
    rules override the ones above.
    """
    text = str(config.get("typst.preamble"))
    return (
        "#let __top_left = top + left\n"
        '#set text(number-type: "lining")\n'
        "#show math.equation.where(block: false): box\n"
        + f'#show math.equation: set text(font: "{config.get("math.font")}")\n'
        + _inline_code_font_rule()
        + (text + "\n" if text else "")
    )


def _inline_code_font_rule() -> str:
    """Return the show rule setting inline ``raw`` in the ``code.inline.font``
    config value, empty when it is ``None``."""
    font = config.get("code.inline.font")
    if font is None:
        return ""
    return f'#show raw.where(block: false): set text(font: "{font}")\n'


@cache
def _inline_code_wrap(
    color: str | None, bg_color: str | None, with_paint: bool
) -> tuple[str, str]:
    """Return the markup opening and closing each inline code run of a text
    holding ``color`` and ``bg_color`` as its inline code colors, both empty
    when the two are ``None``.

    ``bg_color`` puts the run in a filled ``box``: its ``inset`` pads the run
    sideways, and its ``outset`` grows the fill above and below without
    adding to the height of the line. The three lengths are in em of the text
    around the run. ``color`` sets the run in a ``#text`` of that fill.
    ``with_paint=False`` keeps the ``inset``, the one part with a size.
    """
    opening, closing = "", ""
    if bg_color is not None:
        if with_paint:
            opening = (
                f'#box(fill: rgb("{bg_color}"), inset: (x: 0.2em), '
                "outset: (y: 0.2em), radius: 0.16em)["
            )
        else:
            opening = "#box(inset: (x: 0.2em))["
        closing = "]"
    if with_paint and color is not None:
        opening += f'#text(fill: rgb("{color}"))['
        closing = "]" + closing
    return opening, closing


# Function that turns an element into its rendered Typst string. The
# `placeholder` flag means "still take space but emit `#hide[...]`": used
# for fixed children whose content is re-emitted at the top level via
# `#place` and must not double-count in the parent's flow.
RenderNode = Callable[["Element", bool], str]


# Characters backslash-escaped wherever they occur in literal text: each opens a
# Typst markup construct (escape, raw, strong, emphasis, math, code, content
# block, label, reference, no-break space). The backslash comes first: escaping
# it after the others doubles the backslashes they gain.
_TYPST_ESCAPED_CHARACTERS = "\\`*_$#[]<@~"

# A `//` that opens a Typst line comment: every one but the `//` of an
# `http://` or `https://` link, which Typst reads as a link.
_LINE_COMMENT = re.compile(r"(?<!http:)(?<!https:)/(?=/)")

# A list, enum, term or heading marker opening a line: an indent of spaces and
# tabs, then `-`, `+`, `/` or a run of `=` followed by whitespace (group 2), or
# digits followed by a dot and whitespace (group 3).
_LINE_START_MARKER = re.compile(
    r"^([ \t]*)(?:([-+/]|=+)(?=\s)|([0-9]+)(?=\.\s))", re.MULTILINE
)

# The characters a line holding a :data:`_LINE_START_MARKER` can open with.
_LINE_START_MARKER_OPENINGS = " \t-+/=0123456789"

# The opening of text that Typst reads as a continuation of an embedded
# `#strong[...]` or `#emph[...]` call right before it: arguments, a `;` that
# ends the call and is consumed, or a field access.
_CALL_CONTINUATION = re.compile(r"[(;]|\.(?=[^\W\d])")


def _escape_line_start_marker(match: re.Match[str]) -> str:
    """Escape the marker :data:`_LINE_START_MARKER` matched, keeping its text."""
    indent, symbol, digits = match.groups()
    if symbol is not None:
        return f"{indent}\\{symbol}"
    return f"{indent}{digits}\\"


def _text_run_to_typst(
    text: str, at_line_start: bool, follows_function_call: bool
) -> str:
    """Emit literal ``text`` as Typst markup that renders exactly ``text``.

    Every character in :data:`_TYPST_ESCAPED_CHARACTERS` is backslash-escaped,
    as are the ``//`` of a line comment, the ``?`` of a ``-?`` soft hyphen, and
    a list, enum, term or heading marker that opens a line: ``at_line_start``
    says the text opens one, and every newline in it opens another. With
    ``follows_function_call`` the text comes right after an embedded
    ``#strong[...]`` or ``#emph[...]``, and an opening Typst reads as part of
    that call is escaped too. Typst's typographic shorthands (smart quotes,
    ``--`` and ``---`` dashes, ``...``, a ``-`` before a digit as a minus sign)
    and its ``http://`` links stay active.
    """
    out = text
    for c in _TYPST_ESCAPED_CHARACTERS:
        if c in out:
            out = out.replace(c, "\\" + c)
    if "//" in out:
        out = _LINE_COMMENT.sub(r"\\/", out)
    if "-?" in out:
        out = out.replace("-?", "-\\?")
    if "\n" in out or (at_line_start and out[:1] in _LINE_START_MARKER_OPENINGS):
        head, newline, tail = ("", "", out) if at_line_start else out.partition("\n")
        out = head + newline + _LINE_START_MARKER.sub(_escape_line_start_marker, tail)
    if follows_function_call and _CALL_CONTINUATION.match(out):
        out = "\\" + out
    return out


# Verbatim emission: every ASCII punctuation character is backslash-escaped
# (Typst renders any escaped punctuation literally) and every space becomes a
# no-break space, which Typst never collapses. This shuts off all markup-mode
# processing: smart quotes and dashes, comments, references, labels, lists.
_VERBATIM_ESCAPE = {ord(c): f"\\{c}" for c in string.punctuation} | {
    ord(" "): " "
}


def _verbatim_to_typst(s: str) -> str:
    """Emit ``s`` as literal Typst markup, exact characters and spacing."""
    return s.translate(_VERBATIM_ESCAPE)


def _leaf_text_markup(el: Text, *, with_paint: bool = True) -> str:
    """Emit the Typst markup for a leaf ``Text``'s own content.

    A ``verbatim`` leaf renders its content literally; any other leaf carries
    Markdown markup, translated via :func:`_markdown_to_typst` with its
    inline code runs inside the wrap of :func:`_inline_code_wrap`.
    """
    if el.verbatim:
        return _verbatim_to_typst(el.content)
    code_opening, code_closing = _inline_code_wrap(
        el.inline_code_color, el.inline_code_bg_color, with_paint
    )
    return _markdown_to_typst(el.content, code_opening, code_closing)


@cache
def _markdown_to_typst(s: str, code_opening: str = "", code_closing: str = "") -> str:
    r"""Translate the Markdown markup of ``s`` into Typst markup.

    Parses ``s`` into inline tokens and emits the Typst form of each:
    ``**bold**`` / ``*italic*`` / ``_italic_`` become ``#strong[...]`` /
    ``#emph[...]``, which hold mid-word; ``` `code` ``` and ``$math$`` keep
    their verbatim bodies, a code run set between ``code_opening`` and
    ``code_closing``; a hard line break becomes Typst's ``\`` line break,
    and literal text goes through :func:`_text_run_to_typst`.
    """
    return _inline_to_typst(parse_markup(s), code_opening, code_closing)


def _inline_to_typst(nodes: list[Inline], code_opening: str, code_closing: str) -> str:
    """Emit the Typst markup for a list of inline tokens.

    The tokens open a content block, which opens a line; a hard line break
    opens the next one. ``code_opening`` and ``code_closing`` go around each
    code run: a function call when not empty.
    """
    out: list[str] = []
    at_line_start = True
    follows_function_call = False
    for node in nodes:
        if isinstance(node, TextRun):
            out.append(
                _text_run_to_typst(node.text, at_line_start, follows_function_call)
            )
        elif isinstance(node, Bold):
            body = _inline_to_typst(node.children, code_opening, code_closing)
            out.append(f"#strong[{body}]")
        elif isinstance(node, Italic):
            body = _inline_to_typst(node.children, code_opening, code_closing)
            out.append(f"#emph[{body}]")
        elif isinstance(node, Code):
            out.append(f"{code_opening}`{node.text}`{code_closing}")
        elif isinstance(node, Math):
            out.append(f"$ {node.raw} $" if node.display else f"${node.raw}$")
        elif isinstance(node, LineBreak):
            out.append("\\\n")
        at_line_start = isinstance(node, LineBreak)
        follows_function_call = isinstance(node, (Bold, Italic)) or (
            isinstance(node, Code) and bool(code_closing)
        )
    return "".join(out)


def _math_fragment_markup(node: Text, hidden_ids: set[int]) -> str:
    """Render one math fragment as inner equation markup (no outer ``$``).

    A fragment with style overrides wraps its body in ``#text(...)[$ ... $]``,
    keeping one outer equation so math spacing is preserved; a plain fragment
    contributes its raw math source. A fragment that is ``hidden`` or whose
    ``id()`` is in ``hidden_ids`` is wrapped in ``hide`` to hold its place.
    """
    if node.children:
        inner = "".join(_math_fragment_markup(c, hidden_ids) for c in node.children)
    else:
        inner = node.content
    attrs = ", ".join(_text_style_attrs(node))
    has_move = node.offset.x != 0 or node.offset.y != 0
    if attrs:
        frag = f"#text({attrs})[$ {inner} $]"
    elif node.angle or node.scale_factor != 1 or has_move:
        # The transform wraps and the `#move` embed the body as content;
        # re-enter math to keep the fragment's equation typesetting inside.
        frag = f"$ {inner} $"
    else:
        frag = inner
    frag = _wrap_move(node, _wrap_transforms(node, frag))
    if node.hidden or id(node) in hidden_ids:
        return f"#hide($ {frag} $)"
    return frag


def _math_run_markup(el: Text, hidden_ids: set[int] = frozenset()) -> str:
    """Render a math-run ``Text`` as one ``$...$`` equation.

    Fragments render in source order inside one equation: a plain fragment
    contributes its raw math source, a styled fragment wraps its body in a
    ``#text`` call, and a hidden or not-yet-revealed fragment is wrapped in
    ``hide`` to hold its place without drawing.
    """
    body = "".join(_math_fragment_markup(c, hidden_ids) for c in el.children)
    return f"$ {body} $" if el.math_display else f"${body}$"


_DEFAULT_FILL_COLOR = "black"
_DEFAULT_STROKE_COLOR = "black"


def _wrap_rotate(el: Element, body: str) -> str:
    """Wrap ``body`` in a centred ``#rotate`` when ``el`` carries an angle.

    ``el.angle`` is in degrees counterclockwise (slide coordinates are
    y-up); Typst's ``#rotate`` turns clockwise, and the emitted sign is
    negated. ``reflow: true`` grows the layout box to the rotated
    content's bounding box; ``measure(...)`` then reports the rotated
    axis-aligned extents and the element's bbox reflects the rotation.
    The ``#box`` keeps the rotation inline: a bare ``#rotate`` is a block
    that breaks the surrounding paragraph. An inline run spins in place
    within its line.
    """
    if not body or not el.angle:
        return body
    return (
        f"#box(rotate({-el.angle}deg, origin: center + horizon, "
        f"reflow: true)[{body}])"
    )


def _wrap_scale(el: Element, body: str) -> str:
    """Wrap ``body`` in a centred ``#scale`` when ``el`` carries a scale factor.

    ``reflow: true`` sizes the layout box to the scaled content;
    ``measure(...)`` then reports the scaled extents and the element's
    bbox reflects the scale. The ``#box`` keeps the transform inline: an
    inline run scales within its own line. A :class:`Group` body is left
    bare: its factor records the rigid scale applied through it, and each
    rendered piece carries its own transform.
    """
    if not body or el.scale_factor == 1 or isinstance(el, Group):
        return body
    return (
        f"#box(scale({el.scale_factor * 100}%, origin: center + horizon, "
        f"reflow: true)[{body}])"
    )


def _wrap_transforms(el: Element, body: str) -> str:
    """Apply ``el``'s visual transforms to ``body``: scale, then rotation."""
    return _wrap_rotate(el, _wrap_scale(el, body))


def _wrap_move(el: Element, body: str) -> str:
    """Wrap ``body`` in an in-place ``#move`` by the :attr:`offset` of an
    ``"inline"`` ``el``; any other ``body`` is returned as it is.

    Slide coordinates are y-up, Typst's y-down: a positive shift on y takes
    a negative ``dy``. The ``#move`` draws the body displaced with no reflow,
    leaving its slot in the line, and the ``#box`` keeps it inline.
    """
    if el.placement != "inline" or (el.offset.x == 0 and el.offset.y == 0):
        return body
    return f"#box(move(dx: {el.offset.x}cm, dy: {-el.offset.y}cm)[{body}])"


def _transformed_size(el: Element, width: float, height: float) -> tuple[float, float]:
    """Return the size of the box ``el``'s transforms give a ``width`` by
    ``height`` body: scaled by ``scale_factor``, then grown to the extents of
    its rotation by ``angle``, as ``reflow: true`` sizes it."""
    theta = math.radians(el.angle)
    cos_t, sin_t = abs(math.cos(theta)), abs(math.sin(theta))
    return (
        el.scale_factor * (width * cos_t + height * sin_t),
        el.scale_factor * (width * sin_t + height * cos_t),
    )


def _bare(el: Element, transforms: bool = True) -> str:
    """Render ``el`` without `#place`/`#hide` wrappers (size-measurement form).

    Used by the measurer to ask Typst for the *isolated* size of each
    element via ``measure(...)``. Fill is dropped (it does not affect
    glyph metrics); positioning and visibility are not represented either.
    ``"omitted"`` children contribute nothing to the parent's size.
    ``transforms=False`` leaves out ``el``'s own rotation and scale, which
    :func:`_transformed_size` applies to the size measured.
    """
    if isinstance(el, Text):
        if el.is_math_run:
            inner = _math_run_markup(el)
        elif el.children:
            inner = "".join(_bare(c) for c in el.children if c.placement != "omitted")
        else:
            inner = _leaf_text_markup(el, with_paint=False)
        body = _wrap_text_attrs(el, inner, with_paint=False)
        if el.max_width is not None:
            # Width is measured from the leading-free body (leading does
            # not affect width); height from the leading-carrying body so
            # the recorded bbox reflects the wrapped line spacing.
            body = _wrap_max_width(body, _wrap_line_gap(body, el.line_gap), el.max_width)
        return _wrap_transforms(el, body) if transforms else body
    leaf = _leaf_markup(el)
    if leaf is not None:
        return _wrap_transforms(el, leaf) if transforms else leaf
    # Groups (and any unknown leaf) contribute nothing to size: the
    # group's bbox is computed as the union of children in `_assign`,
    # so the per-element measurement record is intentionally empty.
    return ""


def _transparentize(value: str, opacity: float) -> str:
    """Wrap a Typst colour ``value`` in ``.transparentize(...)`` when ``opacity < 1``."""
    if opacity == 1:
        return value
    return f"{value}.transparentize({(1.0 - opacity) * 100}%)"


def _typst_gradient(grad: Gradient, opacity: float) -> str:
    """Emit the Typst ``gradient.linear``, ``gradient.radial`` or
    ``gradient.conic`` of ``grad``.

    ``opacity`` is applied per stop; a Typst gradient carries no
    transparency of its own. Each stop becomes ``(colour, N%)``.
    """
    stops = []
    for hex_color, pos in grad.stops:
        c = _transparentize(f'rgb("{hex_color}")', opacity)
        stops.append(f"({c}, {pos * 100}%)")
    body = ", ".join(stops)
    if grad.kind == "linear":
        angle = f", angle: {grad.angle}deg" if grad.angle else ""
        return f"gradient.linear({body}{angle})"
    cx, cy = grad.center
    center = f"center: ({cx * 100}%, {cy * 100}%)"
    if grad.kind == "conic":
        angle = f", angle: {grad.angle}deg" if grad.angle else ""
        return f"gradient.conic({body}, {center}{angle})"
    focal = ""
    if grad.focal_center is not None:
        fx, fy = grad.focal_center
        focal += f", focal-center: ({fx * 100}%, {fy * 100}%)"
    if grad.focal_radius:
        focal += f", focal-radius: {grad.focal_radius * 100}%"
    return f"gradient.radial({body}, {center}, radius: {grad.radius * 100}%{focal})"


def _typst_paint(color: str | Gradient | None, opacity: float, default: str) -> str:
    """Resolve a paint (hex, :class:`Gradient`, or ``None``) to a Typst value.

    ``None`` falls back to ``default``. ``opacity`` transparentizes a solid
    colour, or each stop of a gradient.
    """
    if isinstance(color, Gradient):
        return _typst_gradient(color, opacity)
    c = f'rgb("{color}")' if color is not None else default
    return _transparentize(c, opacity)


def _typst_fill(
    color: str | Gradient | None, opacity: float | None, *, zero_is_none: bool = True
) -> str:
    """Resolve a fill colour and its opacity into a Typst ``fill:`` value.

    With ``zero_is_none`` (the default), ``opacity == 0`` returns ``"none"`` —
    the "no fill" value. With ``zero_is_none=False``, ``opacity == 0`` is a
    fully transparent paint instead, for contexts where Typst rejects
    ``fill: none`` (such as ``#text``). ``color`` is a hex string, a
    :class:`Gradient`, or ``None`` (falling back to ``"black"``).
    """
    op = 1.0 if opacity is None else opacity
    if op == 0 and zero_is_none:
        return "none"
    return _typst_paint(color, op, _DEFAULT_FILL_COLOR)


def _fill_opacity(el: Drawable) -> float:
    """Return the opacity of ``el``'s fill: ``fill_opacity`` times ``opacity``."""
    fill = 1.0 if el.fill_opacity is None else el.fill_opacity
    return fill if el.opacity is None else fill * el.opacity


def _typst_dash(dash: str | list[float]) -> str:
    """Translate a dash preset name or a list of cm lengths to a Typst dash value.

    A string is a Typst preset (``"dashed"``, ...); a list becomes a length
    array (``(0.2cm, 0.1cm)``).
    """
    if isinstance(dash, str):
        return f'"{dash}"'
    inner = ", ".join(f"{x}cm" for x in dash)
    return f"({inner},)" if len(dash) == 1 else f"({inner})"


def _typst_stroke(el: Drawable) -> str:
    """Resolve an element's stroke fields into a Typst ``stroke:`` value.

    Returns ``"none"`` when ``stroke_width`` is ``None`` or ``0`` (the
    canonical "no stroke" case). With only width and colour set, emits the
    compact ``"<width>cm + <paint>"``; when ``stroke_dash``/``stroke_cap``/
    ``stroke_join`` are present, emits a ``stroke(...)`` call carrying them.
    ``stroke_opacity`` times ``opacity`` transparentizes the paint; the paint falls back to
    ``"black"`` when ``stroke_color`` is ``None``.
    """
    w = 0.0 if el.stroke_width is None else el.stroke_width
    if w == 0:
        return "none"
    op = 1.0 if el.stroke_opacity is None else el.stroke_opacity
    if el.opacity is not None:
        op *= el.opacity
    paint = _typst_paint(el.stroke_color, op, _DEFAULT_STROKE_COLOR)
    if el.stroke_dash is None and el.stroke_cap is None and el.stroke_join is None:
        return f"{w}cm + {paint}"
    parts = [f"paint: {paint}", f"thickness: {w}cm"]
    if el.stroke_cap is not None:
        parts.append(f'cap: "{el.stroke_cap}"')
    if el.stroke_join is not None:
        parts.append(f'join: "{el.stroke_join}"')
    if el.stroke_dash is not None:
        parts.append(f"dash: {_typst_dash(el.stroke_dash)}")
    return f"stroke({', '.join(parts)})"


def _text_style_attrs(el: Text, *, with_paint: bool = True) -> list[str]:
    """Return the ``#text`` attributes carrying a :class:`Text`'s style.

    Each field it holds becomes one attribute; a field left at ``None``
    is omitted and inherits from the surrounding context. A standalone
    :class:`Text` carries an explicit font and size, so the rendered
    output never relies on Typst's implicit fallback; a math fragment
    holds only the fields it overrides, and an empty result means
    "inherit everything from the equation". ``with_paint=False`` drops
    ``fill``/``stroke``: neither affects glyph metrics, so the
    measurement form omits them to keep the aux document small. A
    ``verbatim`` leaf turns off contextual alternates (``calt``), the
    feature that joins ``<=`` or ``==`` into one glyph in some monospaced
    fonts.
    """
    attrs: list[str] = []
    if el.verbatim:
        attrs.append("features: (calt: 0)")
    if el.font is not None:
        attrs.append(f'font: "{el.font}"')
    if el.fontsize is not None:
        attrs.append(f"size: {el.fontsize}pt")
    if el.weight is not None:
        weight = f'"{el.weight}"' if isinstance(el.weight, str) else el.weight
        attrs.append(f"weight: {weight}")
    if el.style is not None:
        attrs.append(f'style: "{el.style}"')
    if el.letter_spacing is not None:
        attrs.append(f"tracking: {el.letter_spacing}em")
    if el.stretch is not None:
        attrs.append(f"stretch: {el.stretch}%")
    if with_paint and not (
        el.fill_color is None and el.fill_opacity is None and el.opacity is None
    ):
        attrs.append(
            f"fill: {_typst_fill(el.fill_color, _fill_opacity(el), zero_is_none=False)}"
        )
    if with_paint and not (el.stroke_color is None and el.stroke_width is None):
        attrs.append(f"stroke: {_typst_stroke(el)}")
    return attrs


def _wrap_text_attrs(el: Text, inner: str, *, with_paint: bool = True) -> str:
    """Wrap ``inner`` in a ``#text(...)`` call carrying ``el``'s style.

    A leaf with ``underline`` or ``strike`` wraps its body in ``#underline``
    or ``#strike`` inside that call, where the line takes the text's fill; a
    composite leaves the line to its leaves. The line takes no room, and
    ``with_paint=False`` drops it.
    """
    attrs = _text_style_attrs(el, with_paint=with_paint)
    if with_paint and not el.children:
        if el.underline:
            inner = f"#underline[{inner}]"
        if el.strike:
            inner = f"#strike[{inner}]"
    return f'#text({", ".join(attrs)})[{inner}]'


def _wrap_max_width(measure_body: str, render_body: str, max_width: float) -> str:
    """Box ``render_body`` at ``min(natural width, max_width)`` cm.

    The box width is resolved at Typst's ``#context`` time from the
    natural width of ``measure_body`` (probe-free, so it measures the
    plain glyphs), giving shrink-to-fit wrapping: the body keeps its
    natural width until it would exceed ``max_width``, then wraps.
    ``render_body`` is what actually flows inside the box; it may carry
    the measurer's inline x-probes, which are zero-width and so must be
    kept out of the width measurement.
    """
    return (
        f"#context {{ let __w = calc.min(measure([{measure_body}]).width, "
        f"{max_width}cm); box(width: __w)[{render_body}] }}"
    )


def _wrap_line_gap(body: str, line_gap: float) -> str:
    """Prefix ``body`` with a ``#set par(leading: ...)`` rule.

    ``leading`` is the gap between the bottom edge of one line box and
    the top edge of the next, so this fixes a wrapped paragraph's
    inter-line gap at ``line_gap`` cm. Meaningful only inside the
    width-constrained box where the text wraps; on a single line it has
    no visible effect. The rule scopes to the enclosing content block.
    """
    return f"#set par(leading: {line_gap}cm); {body}"


def _wrap_align(body: str, text_align: str | None) -> str:
    """Wrap ``body`` in ``#align(...)`` to align its lines, or return it as is.

    Only meaningful inside a width-constrained box (the wrapped text);
    the alignment value (``"left"``/``"center"``/``"right"``) is a valid
    Typst alignment keyword.
    """
    if text_align is None:
        return body
    return f"#align({text_align})[{body}]"


def _typst_radius(corner_radius: float | dict[str, float]) -> str:
    """Emit the ``radius:`` argument of a ``#rect`` or a ``#box``, empty when
    every corner is sharp.

    A float becomes a single length; a dict becomes the per-corner dictionary
    Typst takes, with the corners left out staying sharp.
    """
    if isinstance(corner_radius, dict):
        entries = ", ".join(
            f"{corner}: {radius}cm" for corner, radius in corner_radius.items()
        )
        return f", radius: ({entries})" if entries else ""
    return f", radius: {corner_radius}cm" if corner_radius else ""


def _shape_markup(el: Rectangle | Circle | Ellipse) -> str:
    """Emit the Typst body for a filled shape primitive.

    Dispatches on the concrete type to ``#rect`` / ``#circle`` /
    ``#ellipse``. The fill/stroke pair comes from the element's own
    ``fill_color``/``fill_opacity``/``stroke_color``/``stroke_width``
    fields, resolved locally — no parent walk.
    """
    fill = _typst_fill(el.fill_color, _fill_opacity(el))
    stroke = _typst_stroke(el)
    if isinstance(el, Rectangle):
        radius = _typst_radius(el.corner_radius)
        return (
            f"#rect(width: {el.width}cm, height: {el.height}cm, "
            f"fill: {fill}, stroke: {stroke}{radius})"
        )
    if isinstance(el, Circle):
        return f"#circle(radius: {el.radius}cm, " f"fill: {fill}, stroke: {stroke})"
    return (
        f"#ellipse(width: {el.width}cm, height: {el.height}cm, "
        f"fill: {fill}, stroke: {stroke})"
    )


def _line_markup(el: Line) -> str:
    """Emit the Typst body for a :class:`Line`.

    The endpoints are normalized to the bbox's top-left in Typst's
    y-down local frame, so the segment draws inside its own bounding
    box and ``measure(...)`` returns ``(|dx|, |dy|)`` — matching the
    element's intrinsic width/height. A line with no stroke is an empty
    ``#box`` of that size: Typst's ``#line`` takes no ``stroke: none``.
    """
    sx, sy = el.start.x, el.start.y
    ex, ey = el.end.x, el.end.y
    left = min(sx, ex)
    top = max(sy, ey)
    stroke = _typst_stroke(el)
    if stroke == "none":
        return f"#box(width: {abs(ex - sx)}cm, height: {abs(ey - sy)}cm)"
    return (
        f"#line(start: ({sx - left}cm, {top - sy}cm), "
        f"end: ({ex - left}cm, {top - ey}cm), stroke: {stroke})"
    )


def _local_point(p, left: float, top: float) -> str:
    """Map a local-frame point to Typst's y-down box frame as ``(x cm, y cm)``.

    ``left`` is the minimum x and ``top`` the maximum y over the shape's
    points, so the emitted coordinate is offset to the bbox's top-left
    corner and the y axis is flipped to Typst's downward convention. The
    shape then draws inside its own bounding box and ``measure(...)``
    returns the intrinsic extents.
    """
    return f"({p.x - left}cm, {top - p.y}cm)"


def _polygon_markup(el: Polygon) -> str:
    """Emit the Typst body for a :class:`Polygon`.

    Vertices are normalized to the bbox's top-left in Typst's y-down
    frame; ``#polygon`` closes the path automatically.
    """
    fill = _typst_fill(el.fill_color, _fill_opacity(el))
    stroke = _typst_stroke(el)
    left = min(p.x for p in el.points)
    top = max(p.y for p in el.points)
    verts = ", ".join(_local_point(p, left, top) for p in el.points)
    return f"#polygon(fill: {fill}, stroke: {stroke}, {verts})"


def _points_extent(points: np.ndarray) -> tuple[float, float, float, float]:
    """Return ``(left, top, width, height)`` of the box bounding an ``(N, 2)`` array."""
    left = float(points[:, 0].min())
    top = float(points[:, 1].max())
    return left, top, float(points[:, 0].max()) - left, top - float(points[:, 1].min())


def _curve_space_markup(el: Curve) -> str:
    """Emit an empty box matching the box of :func:`_curve_markup`, without the path."""
    _, _, width, height = _points_extent(el._local_points)
    return f"#box(width: {width}cm, height: {height}cm)"


def _curve_markup(el: Curve) -> str:
    """Emit the Typst body for a :class:`Curve`.

    Each segment maps to its ``curve.*`` form; all points are normalized
    to the bbox's top-left in Typst's y-down frame. The ``#curve`` sits
    inside a ``#box`` sized to the control-point bbox, which fixes
    ``measure(...)`` to that size for placement and anchoring. (Typst's
    native ``measure`` of a curve pins the box to the curve's origin and
    drops extents on the negative side.) The path lies within the convex
    hull of its control points, the box that bounds it.

    The points are mapped in one array operation and handed out in
    segment order, the order of ``Curve._local_points``.
    """
    fill = _typst_fill(el.fill_color, _fill_opacity(el))
    stroke = _typst_stroke(el)
    points = el._local_points
    left, top, width, height = _points_extent(points)
    locs = iter(
        [
            f"({x}cm, {y}cm)"
            for x, y in zip((points[:, 0] - left).tolist(), (top - points[:, 1]).tolist())
        ]
    )

    parts: list[str] = [f"fill: {fill}", f"stroke: {stroke}"]
    for seg in el.segments:
        if isinstance(seg, MoveTo):
            parts.append(f"curve.move({next(locs)})")
        elif isinstance(seg, LineTo):
            parts.append(f"curve.line({next(locs)})")
        elif isinstance(seg, CubicTo):
            parts.append(f"curve.cubic({next(locs)}, {next(locs)}, {next(locs)})")
        elif isinstance(seg, QuadTo):
            parts.append(f"curve.quad({next(locs)}, {next(locs)})")
        elif isinstance(seg, Close):
            parts.append('curve.close(mode: "straight")')
    return (
        f"#box(width: {width}cm, height: {height}cm)"
        f"[#curve({', '.join(parts)})]"
    )


def _spacer_markup(el: VSpace | HSpace) -> str:
    """Emit an invisible box matching a spacer's intrinsic size."""
    if isinstance(el, VSpace):
        return f"#box(width: 0cm, height: {el.height}cm)"
    return f"#box(width: {el.width}cm, height: 0cm)"


def _escape_typst_string(s: str) -> str:
    """Escape ``s`` for a Typst double-quoted string literal."""
    return s.replace("\\", "\\\\").replace('"', '\\"')


def _typst_file_path(path: str) -> str:
    """Return ``path`` resolved to an absolute filesystem path, escaped for a
    Typst string literal.

    An absolute path loads identically from the measurer's aux ``.typ`` and
    the renderer's in-memory source: both compile with the Typst root at ``/``.
    """
    return _escape_typst_string(str(Path(path).resolve()))


def _image_file_markup(path: str, width: float | None, height: float | None) -> str:
    """Emit ``#image(...)`` drawing the file at ``path`` at ``width`` x ``height`` cm.

    Only the dimensions that are set are emitted, so Typst keeps the file's
    aspect ratio for any left free.
    """
    attrs = [f'"{_typst_file_path(path)}"']
    if width is not None:
        attrs.append(f"width: {width}cm")
    if height is not None:
        attrs.append(f"height: {height}cm")
    return f"#image({', '.join(attrs)})"


def _image_markup(el: Image) -> str:
    """Emit the Typst body for an :class:`Image`.

    The dimensions follow :func:`_image_file_markup`. A crop divides them by
    its own fractions: they size the piece it names, not the whole file.

    Crop and mask compose into one visible rectangle of the file, shown
    inside a ``#box(clip: true)`` that measures the rendered image. Both of
    the windowed image's dimensions are pinned, the missing one derived from
    the file's natural ratio: inside the clipping box an unpinned dimension
    is the box's own, which draws a different rectangle of the file. The
    image sits in a block of its own full height, which holds it against
    the top of the box, moved by the negative offset that lands the
    rectangle's top-left at the box origin.

    A corner radius rounds the corners of that clipping box; an image with
    neither crop nor mask sits in a ``#box(clip: true)`` of its own size.
    """
    crop_x, crop_y, crop_w, crop_h = el.crop_window or (0.0, 0.0, 1.0, 1.0)
    width = None if el.width is None else el.width / crop_w
    height = None if el.height is None else el.height / crop_h
    radius = _typst_radius(el.corner_radius)
    if el.crop_window is None and el.mask_window is None:
        body = _image_file_markup(el.path, width, height)
        return f"#box(clip: true{radius})[{body}]" if radius else body
    path = _typst_file_path(el.path)
    mask_x, mask_y, mask_w, mask_h = el.mask_window or (0.0, 0.0, 1.0, 1.0)
    x = crop_x + mask_x * crop_w
    y = crop_y + mask_y * crop_h
    w = mask_w * crop_w
    h = mask_h * crop_h
    if width is not None and height is not None:
        sizes = f"let iw = {width}cm; let ih = {height}cm; "
    elif width is not None:
        sizes = f"let iw = {width}cm; let ih = iw * (nat.height / nat.width); "
    elif height is not None:
        sizes = f"let ih = {height}cm; let iw = ih * (nat.width / nat.height); "
    else:
        sizes = "let iw = nat.width; let ih = nat.height; "
    return (
        f'#context {{ let nat = measure(image("{path}")); {sizes}'
        f'let im = image("{path}", width: iw, height: ih); '
        f"box(clip: true, width: iw * {w}, height: ih * {h}{radius}, "
        f"block(height: ih, move(dx: -iw * {x}, dy: -ih * {y}, im))) }}"
    )


def _video_markup(el: Video) -> str:
    """Emit the Typst body for a :class:`Video`: its preview image inside a ``#box``.

    The box is inline-level and is the element the renderer's
    ``<mate-video-K>`` label attaches to. It passes Typst's default for every
    property it takes, out of reach of a ``set box`` rule in the user
    preamble, and leaves the preview's size and look as they are.
    """
    return (
        "#box(width: auto, height: auto, baseline: 0pt, fill: none, "
        "stroke: none, radius: 0pt, inset: 0pt, outset: 0pt, clip: false)"
        f"[{_image_file_markup(el.preview, el.width, el.height)}]"
    )


def _leaf_markup(el: Element) -> str | None:
    """Return the Typst body for a type-uniform leaf, or ``None``.

    Covers the elements whose body is the same in every pass — shapes, lines,
    images, videos, spacers. Returns ``None`` for :class:`Text` and
    :class:`Group`, whose body depends on the pass (fill, hide, inline
    probes) and is built by each caller.
    """
    if isinstance(el, (Rectangle, Circle, Ellipse)):
        return _shape_markup(el)
    if isinstance(el, Line):
        return _line_markup(el)
    if isinstance(el, Polygon):
        return _polygon_markup(el)
    if isinstance(el, Curve):
        return _curve_markup(el)
    if isinstance(el, Image):
        return _image_markup(el)
    if isinstance(el, Video):
        return _video_markup(el)
    if isinstance(el, (VSpace, HSpace)):
        return _spacer_markup(el)
    return None


def _collect_fixed(el: Element) -> list[Element]:
    """Gather descendants of ``el`` whose ``placement == "fixed"``.

    Stops descending into a fixed child (it becomes its own ``#place``
    root); inline children are walked through transparently. Omitted
    subtrees are ignored.
    """
    out: list[Element] = []
    for c in el.children:
        if c.placement == "omitted":
            continue
        if c.placement == "fixed":
            out.append(c)
        else:
            out.extend(_collect_fixed(c))
    return out


def _placed_nodes(el: Element) -> list[Element]:
    """Return ``el`` and every fixed descendant, in tree order.

    These are the nodes that each get a ``#place`` block of their own.
    """
    out = [el]
    for sub in _collect_fixed(el):
        out.extend(_placed_nodes(sub))
    return out


def _placed_body(el: Element, render_node: RenderNode) -> str:
    """Return the body ``el`` carries inside its own ``#place`` block.

    A fixed descendant sits outside any ancestor's ``#hide`` wrapper: the
    effective-hidden flag is applied here so an ancestor's ``hidden=True``
    reaches it.
    """
    body = render_node(el, False)
    if not el.hidden and el.get_effective_hidden():
        body = f"#hide[{body}]"
    return body


def _place_line(el: Element, body: str, canvas: tuple[float, float] | None) -> str:
    """Emit the ``#place`` block that draws ``body`` at ``el``'s position.

    Slide coordinates are y-up with origin at the slide centre; Typst's
    page coordinates are y-down with origin at the page's top-left. The
    body's left edge in user coordinates is ``_pos.x - h_mul * w`` and
    its top edge is ``_pos.y + (1 - v_mul) * h`` where
    ``(h_mul, v_mul)`` are the anchor's offset multipliers. ``canvas``
    controls how those user-coordinate values are mapped onto the
    Typst page:

    - ``canvas=(W, H)`` (renderer mode): apply the full user→Typst
      transform: ``dx = _pos.x + W/2 - h_mul * w`` and
      ``dy = H/2 - _pos.y - (1 - v_mul) * h``. ``anchor="top-left"``
      collapses to constants ``dx = _pos.x + W/2``, ``dy = H/2 - _pos.y``
      with no inline ``measure(...)``.
    - ``canvas=None`` (measurer/aux-doc mode): no centring or y-flip is
      applied. ``dx`` matches the user-coordinate left edge directly
      and ``dy = _pos.y + (1 - v_mul) * h``. The aux doc never needs
      to be visually correct — only the inline ``here().position().x``
      probes are read back, and they recover the user-coordinate x
      because the fixed ancestor's left edge sits at user-x in the aux
      doc too.

    Every other anchor wraps the placement in
    ``#context { let __s = measure(__b); ... }`` so Typst supplies the
    body's measured size at compile time; Python still doesn't measure
    for rendering.
    """
    h_mul, v_mul = anchor_offsets(el._anchor)
    if canvas is None:
        dx_const = el._pos.x
        dy_const = el._pos.y
        # Aux doc keeps Typst's native y-down within the placed block,
        # so the body's top edge sits `+ (1 - v_mul) * h` below the
        # anchor point (matches the user-coord top edge `_pos.y +
        # (1 - v_mul) * h` because we treat user-y as Typst-y here).
        dy_h_sign = 1.0
    else:
        W, H = canvas
        dx_const = el._pos.x + W / 2
        dy_const = H / 2 - el._pos.y
        # Renderer flips y: a larger (1 - v_mul) * h moves the body's
        # top *up* in user-y, which is *down* in Typst-y, so subtract.
        dy_h_sign = -1.0
    # ``"top-left"`` is the only anchor with both multipliers zero
    # (h_mul == 0 and (1 - v_mul) == 0); skip the contextual measure.
    if h_mul == 0 and v_mul == 1:
        line = f"#place(__top_left, dx: {dx_const}cm, dy: {dy_const}cm, " f"[{body}])"
    else:
        dx_expr = f"{dx_const}cm"
        if h_mul != 0:
            dx_expr += f" - {h_mul} * __s.width"
        dy_expr = f"{dy_const}cm"
        if v_mul != 1:
            dy_coef = dy_h_sign * (1.0 - v_mul)
            sign = "-" if dy_coef < 0 else "+"
            dy_expr += f" {sign} {abs(dy_coef)} * __s.height"
        line = (
            "#context { "
            f"let __b = [{body}]; "
            "let __s = measure(__b); "
            f"place(__top_left, dx: {dx_expr}, dy: {dy_expr}, __b) "
            "}"
        )
    return line


def _render_placed(
    el: Element,
    render_node: RenderNode,
    canvas: tuple[float, float] | None = None,
) -> list[tuple[float, str]]:
    """Emit ``#place`` blocks for ``el`` and every fixed descendant.

    Each block is the :func:`_place_line` of one node's :func:`_placed_body`.
    Fixed descendants are emitted as siblings (not nested) so Typst's flow
    doesn't stack them inside the parent: only the explicit dx/dy decide
    position.

    Parameters
    ----------
    el : Element
        Fixed root.
    render_node : RenderNode
        Backend-specific body renderer (renderer vs measurer differ
        only in this callable).
    canvas : tuple[float, float] or None
        ``(width, height)`` of the slide in cm for renderer mode, or
        ``None`` for the measurer's aux-doc mode (see :func:`_place_line`).

    Returns
    -------
    list[tuple[float, str]]
        One ``(z_order, line)`` pair per placed node, in tree order.
    """
    out: list[tuple[float, str]] = []
    for node in _placed_nodes(el):
        line = _place_line(node, _placed_body(node, render_node), canvas)
        out.append((node.get_effective_z_order(), line))
    return out
