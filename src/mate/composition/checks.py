"""Build-time checks over the arranged content, one per ``warn.*`` config key.

Each check is a ``find_*`` returning what it found and a ``log_*`` writing one
warning per entry, opening with the subject the caller names (a slide number, a
figure file).
"""

from __future__ import annotations

import math
import re
from typing import Iterable

import numpy as np

from ..config import config
from ..core.element import Element, measure_all, union_bbox
from ..core.vec import Vec
from ..elements.group import Group
from ..elements.shapes import (
    Arrow,
    Circle,
    CubicTo,
    Curve,
    Ellipse,
    Line,
    LineTo,
    MoveTo,
    QuadTo,
)
from ..elements.spacing import HSpace, VSpace
from ..elements.table import Table
from ..elements.text import Text
from ..log import logger
from ..parser import inlines_to_markdown, parse_markup
from ..parser.ir import Bold, Code, Inline, Italic, LineBreak, Math, TextRun
from .layout import Layout, Region

# An overlap thinner than this in either axis is two boxes touching.
_TOLERANCE = 0.01  # cm

# The chords a Bézier step of a path is read as.
_BEZIER_CHORDS = 8

# The chords the outline of an ellipse or a circle is read as.
_ELLIPSE_CHORDS = 32

# Overlaps smaller than this are below what a reader sees.
_MIN_AREA = 0.01  # cm2

# A paragraph that loses a line shrinks by a line box and its leading; an
# inline formula changes a line's height by a few hundredths of a cm. Half the
# font size tells the two apart.
_LOST_LINE_FRACTION = 0.5
_PT_TO_CM = 2.54 / 72.0

# Characters of an element's text kept in a report line.
_DESCRIPTION_LENGTH = 30

# One word of running text.
_WORD = re.compile(r"\S+")

Collision = tuple[Element, Element, float]
Overflow = tuple[str, float, float]
Widow = tuple[Text, int, str]


def find_overflows(
    layout: Layout, slots: Iterable[tuple[str, Region, list[Element]]] = ()
) -> list[Overflow]:
    """Return the regions holding more than they fit, with the excess in cm.

    Reads the boxes the arrange pass measured, without a query of its own.

    ``slots`` are the ``(region name, region, elements)`` of the groups a
    region holds without stacking, one per ``markdown alternate`` variant.
    A spacer carries their height into the region's stack, which the first
    loop weighs; each group is measured here against the region's width.
    """
    overflows: list[Overflow] = []
    for name, region in layout.regions.items():
        if not region.elements:
            continue
        _, _, width, height = union_bbox(region.elements)
        extra_width = width - region.width
        extra_height = height - region.height
        if extra_width > _TOLERANCE or extra_height > _TOLERANCE:
            overflows.append((name, extra_width, extra_height))
    for name, region, elements in slots:
        if not elements:
            continue
        extra_width = union_bbox(elements)[2] - region.width
        if extra_width > _TOLERANCE:
            overflows.append((name, extra_width, 0.0))
    return overflows


def log_overflows(overflows: list[Overflow], subject: str) -> None:
    """Log one warning per overflowing region, each line opening with ``subject``."""
    for name, extra_width, extra_height in overflows:
        excess = []
        if extra_width > _TOLERANCE:
            excess.append(f"{extra_width:.2f} cm wider")
        if extra_height > _TOLERANCE:
            excess.append(f"{extra_height:.2f} cm taller")
        logger.warning(
            rf"[yellow b]{subject}[/yellow b] content is "
            rf"{' and '.join(excess)} than region [magenta]{name}[/magenta]",
            extra={"markup": True, "highlighter": None},
        )


def _collect(
    el: Element,
    hidden_ids: set[int] | frozenset[int],
    drawing: Arrow | Table | None,
    out: list[tuple[Element, Arrow | Table | None]],
) -> None:
    """Gather the drawn nodes of ``el``'s subtree, each with the drawing it is a piece of.

    A node that draws nothing of its own (a group, a spacer), one that does not
    hold a place (an inline run inside a text, an omitted element) and a hidden
    subtree are left out. The ``Arrow`` or the ``Table`` an element belongs to
    travels down with it: an arrow's shaft and its marker are one drawing, as
    are a table's cells, rules and fills.
    """
    if el.placement == "omitted" or el.hidden or id(el) in hidden_ids:
        return
    if el.placement == "fixed" and not isinstance(el, (Group, VSpace, HSpace)):
        out.append((el, drawing))
    owner = el if isinstance(el, (Arrow, Table)) else drawing
    for child in el.children:
        _collect(child, hidden_ids, owner, out)


def _is_ancestor(el: Element, other: Element) -> bool:
    """Return whether ``el`` is an ancestor of ``other``."""
    node = other.parent
    while node is not None:
        if node is el:
            return True
        node = node.parent
    return False


def _ink_box(el: Element) -> tuple[float, float, float, float]:
    """Return the element's box grown by the ink its stroke lays outside it."""
    x, y, w, h = el.get_bbox()
    width = getattr(el, "stroke_width", None)
    if not width:
        return x, y, w, h
    return x, y, w + width, h + width


def _unrotated_text_against_shape(el: Element, other: Element) -> Text | None:
    """Return the text of a pair made of an unrotated text and a shape, ``None``
    for any other pair."""
    if isinstance(el, Text) == isinstance(other, Text):
        return None
    text = el if isinstance(el, Text) else other
    return None if text.angle else text


def _glyph_reach_box(box: Box) -> Box:
    """Return a text ``box`` grown by half its height above and below, the
    farthest its glyphs reach past it (a subscript, an accent)."""
    x, y, w, h = box
    return x, y, w, 2 * h


def _glyph_box(
    box: tuple[float, float, float, float], reach: tuple[float, float], scale: float
) -> tuple[float, float, float, float]:
    """Return the text ``box`` cut or grown to the top and bottom of its glyphs.

    ``reach`` is how far the ink rises above the box and hangs below it (see
    :func:`~mate.backends.typst.measure_ink_edges`), before the text's
    ``scale``.
    """
    x, y, w, h = box
    top = y + h / 2 + reach[0] * scale
    bottom = y - h / 2 - reach[1] * scale
    return x, (top + bottom) / 2, w, max(top - bottom, 0.0)


def _overlap_area(
    a: tuple[float, float, float, float], b: tuple[float, float, float, float]
) -> float:
    """Return the area shared by two centre-based boxes, ``0`` when they touch."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    width = min(ax + aw / 2, bx + bw / 2) - max(ax - aw / 2, bx - bw / 2)
    height = min(ay + ah / 2, by + bh / 2) - max(ay - ah / 2, by - bh / 2)
    if width <= _TOLERANCE or height <= _TOLERANCE:
        return 0.0
    return width * height


Segment = tuple[Vec, Vec]
Box = tuple[float, float, float, float]


def _segments_of(el: Element) -> list[Segment] | None:
    """Return the straight segments ``el`` draws, or ``None`` for a shape read as a box.

    A :class:`Line` is one segment. A :class:`Curve` with no ``Close`` (an
    open arrow marker, an :class:`Arc`) is the polyline through its steps,
    each Bézier step cut into :data:`_BEZIER_CHORDS` chords. An
    :class:`Ellipse` or a :class:`Circle` is its outline, cut into
    :data:`_ELLIPSE_CHORDS` chords.
    """
    if isinstance(el, Line):
        return [(el.get_start(), el.get_end())]
    if isinstance(el, (Ellipse, Circle)):
        return _ellipse_outline(el)
    if isinstance(el, Curve):
        points: list[Vec] = []
        for segment in el.get_segments():
            if isinstance(segment, (MoveTo, LineTo)):
                points.append(segment.point)
            elif isinstance(segment, CubicTo):
                points.extend(
                    _bezier_chord_ends(
                        points[-1],
                        segment.control_start,
                        segment.control_end,
                        segment.point,
                    )
                )
            elif isinstance(segment, QuadTo):
                points.extend(
                    _bezier_chord_ends(points[-1], segment.control, segment.point)
                )
            else:
                return None
        return list(zip(points, points[1:]))
    return None


def _ellipse_outline(el: Ellipse | Circle) -> list[Segment]:
    """Return the :data:`_ELLIPSE_CHORDS` chords around the outline of ``el``,
    under its scale and rotation."""
    if isinstance(el, Circle):
        semi_x = semi_y = el.radius * el.scale_factor
    else:
        semi_x = el.width / 2 * el.scale_factor
        semi_y = el.height / 2 * el.scale_factor
    center = el.get_bbox_center()
    theta = math.radians(el.angle)
    cos_t, sin_t = math.cos(theta), math.sin(theta)
    points: list[Vec] = []
    for step in range(_ELLIPSE_CHORDS + 1):
        t = 2 * math.pi * step / _ELLIPSE_CHORDS
        x, y = semi_x * math.cos(t), semi_y * math.sin(t)
        points.append(Vec(center.x + x * cos_t - y * sin_t, center.y + x * sin_t + y * cos_t))
    return list(zip(points, points[1:]))


def _bezier_chord_ends(*controls: Vec) -> list[Vec]:
    """Return the end of each of the :data:`_BEZIER_CHORDS` chords along the
    Bézier curve of ``controls``, at evenly spaced parameters (de Casteljau)."""
    ends: list[Vec] = []
    for step in range(1, _BEZIER_CHORDS + 1):
        t = step / _BEZIER_CHORDS
        points = list(controls)
        while len(points) > 1:
            points = [(1 - t) * p + t * q for p, q in zip(points, points[1:])]
        ends.append(points[0])
    return ends


def _segment_crosses_box(
    segment: Segment, half_stroke: float, box: tuple[float, float, float, float]
) -> bool:
    """Return whether ``segment``, grown by ``half_stroke``, enters ``box``.

    Clips the segment against the box's four sides (Liang-Barsky); a
    segment that only grazes a side within the tolerance does not enter.
    """
    p, q = segment
    bx, by, bw, bh = box
    left = bx - bw / 2 - half_stroke + _TOLERANCE
    right = bx + bw / 2 + half_stroke - _TOLERANCE
    bottom = by - bh / 2 - half_stroke + _TOLERANCE
    top = by + bh / 2 + half_stroke - _TOLERANCE
    dx, dy = q.x - p.x, q.y - p.y
    t0, t1 = 0.0, 1.0
    for delta, low, high in ((dx, left - p.x, right - p.x), (dy, bottom - p.y, top - p.y)):
        if delta == 0:
            if low > 0 or high < 0:
                return False
            continue
        enter, leave = sorted((low / delta, high / delta))
        t0, t1 = max(t0, enter), min(t1, leave)
        if t0 >= t1:
            return False
    return True


def _any_segments_cross(first: list[Segment], second: list[Segment]) -> bool:
    """Return whether a segment of ``first`` intersects one of ``second``."""
    if not first or not second:
        return False
    a = np.array([(p.x, p.y, q.x, q.y) for p, q in first])[:, None, :]
    b = np.array([(p.x, p.y, q.x, q.y) for p, q in second])[None, :, :]

    def side(line: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        """The side of each ``line`` the points ``(x, y)`` fall on, by sign."""
        return (line[..., 2] - line[..., 0]) * (y - line[..., 1]) - (
            line[..., 3] - line[..., 1]
        ) * (x - line[..., 0])

    apart_from_second = side(b, a[..., 0], a[..., 1]) * side(b, a[..., 2], a[..., 3]) < 0
    apart_from_first = side(a, b[..., 0], b[..., 1]) * side(a, b[..., 2], b[..., 3]) < 0
    return bool((apart_from_second & apart_from_first).any())


def _half_stroke(el: Element) -> float:
    """Return half the stroke width of ``el``, ``0`` for an unstroked one."""
    return (getattr(el, "stroke_width", None) or 0.0) / 2


def _cross(
    el: Element,
    bbox: tuple[float, float, float, float],
    other: Element,
    other_bbox: tuple[float, float, float, float],
) -> bool:
    """Return whether two drawn elements cross: by segment for a line, an open
    path, an ellipse or a circle, by box for everything else."""
    segments, other_segments = _segments_of(el), _segments_of(other)
    if segments is not None and other_segments is not None:
        return _any_segments_cross(segments, other_segments)
    if segments is not None:
        half = _half_stroke(el)
        return any(_segment_crosses_box(s, half, other_bbox) for s in segments)
    if other_segments is not None:
        half = _half_stroke(other)
        return any(_segment_crosses_box(s, half, bbox) for s in other_segments)
    return True


def _contains(
    outer: tuple[float, float, float, float], inner: tuple[float, float, float, float]
) -> bool:
    """Return whether ``outer`` holds all of ``inner``."""
    ox, oy, ow, oh = outer
    ix, iy, iw, ih = inner
    return (
        ox - ow / 2 <= ix - iw / 2 + _TOLERANCE
        and ox + ow / 2 >= ix + iw / 2 - _TOLERANCE
        and oy - oh / 2 <= iy - ih / 2 + _TOLERANCE
        and oy + oh / 2 >= iy + ih / 2 - _TOLERANCE
    )


def _holds(
    outer_el: Element,
    outer: tuple[float, float, float, float],
    inner: tuple[float, float, float, float],
) -> bool:
    """Return whether the box ``outer`` of ``outer_el`` holds all of ``inner``.

    An :class:`Ellipse` or a :class:`Circle` holds nothing by its box: what
    lies inside its box and clear of its outline crosses nothing.
    """
    return not isinstance(outer_el, (Ellipse, Circle)) and _contains(outer, inner)


def find_collisions(
    roots: Iterable[Element], hidden_ids: set[int] | frozenset[int] = frozenset()
) -> list[Collision]:
    """Return the pairs of drawn boxes that cross, each with the shared area.

    A pair is reported when the two boxes overlap partially and one of the
    two is a text or carries an id: two shapes with neither are layers of a
    drawing. One box holding the other is a deliberate arrangement (a label
    inside a shape, a slide background, the lines of a code block) and is left
    out, as is a body inside the outline of an ellipse or a circle, and the
    pieces of a single arrow or of a single table. The boxes are the measured bounding boxes, except that
    a :class:`Line` (an arrow's shaft included) is its segment, a
    :class:`Curve` with no ``Close`` (an :class:`Arc` included) the chords
    along it, and an :class:`Ellipse` or a :class:`Circle` the chords of its
    outline: it reports against a box its stroke enters and against a
    segment it intersects, and a diagonal shaft passes the boxes its own box
    spans.

    Each box grows by the ink its stroke lays outside it, which gives a
    horizontal line the height a reader sees. Against a shape, the box of an
    unrotated text runs from the top to the bottom of its glyphs; two texts
    compare their line boxes, which stack, and a shape holds a text by its
    line box.

    Measures the elements whose box is cold; the pairs come out ordered by
    descending area.
    """
    bodies: list[tuple[Element, Arrow | Table | None]] = []
    for root in roots:
        _collect(root, hidden_ids, None, bodies)
    cold = [el for el, _ in bodies if el._bbox is None]
    if cold:
        measure_all(cold)
    items = sorted(
        (
            (el, drawing, _ink_box(el), _is_unnamed_shape(el))
            for el, drawing in bodies
        ),
        key=lambda item: item[2][0] - item[2][2] / 2,
    )
    collisions: list[Collision] = []
    # The pairs of an unrotated text and a shape near enough for the glyphs to
    # decide, each as (earlier in the sweep, later, their boxes).
    near: list[tuple[Element, Element, Box, Box]] = []
    active: list[tuple[Element, Arrow | Table | None, Box, bool]] = []
    for el, drawing, bbox, unnamed in items:
        left = bbox[0] - bbox[2] / 2
        active = [item for item in active if item[2][0] + item[2][2] / 2 > left]
        for other, other_drawing, other_bbox, other_unnamed in active:
            if unnamed and other_unnamed:
                continue
            if drawing is not None and drawing is other_drawing:
                continue
            if _is_ancestor(el, other) or _is_ancestor(other, el):
                continue
            if _holds(el, bbox, other_bbox) or _holds(other, other_bbox, bbox):
                continue
            text = _unrotated_text_against_shape(el, other)
            if text is not None:
                text_box, shape_box = (bbox, other_bbox) if text is el else (other_bbox, bbox)
                if _overlap_area(_glyph_reach_box(text_box), shape_box) >= _MIN_AREA:
                    near.append((other, el, other_bbox, bbox))
                continue
            area = _overlap_area(bbox, other_bbox)
            if area < _MIN_AREA:
                continue
            if not _cross(el, bbox, other, other_bbox):
                continue
            collisions.append((other, el, area))
        active.append((el, drawing, bbox, unnamed))
    if near:
        from ..backends.typst import measure_ink_edges

        texts = {id(t): t for pair in near for t in pair[:2] if isinstance(t, Text)}
        reaches = measure_ink_edges(list(texts.values()))
        for first, second, first_box, second_box in near:
            if isinstance(first, Text):
                first_box = _glyph_box(first_box, reaches[id(first)], first.scale_factor)
            else:
                second_box = _glyph_box(second_box, reaches[id(second)], second.scale_factor)
            area = _overlap_area(first_box, second_box)
            if area < _MIN_AREA:
                continue
            if not _cross(first, first_box, second, second_box):
                continue
            collisions.append((first, second, area))
    collisions.sort(key=lambda c: c[2], reverse=True)
    return collisions


def _escape(text: str) -> str:
    """Escape the brackets of ``text`` for a rich-markup log line."""
    return text.replace("[", r"\[")


def _describe(el: Element) -> str:
    """Name an element for a report line."""
    name = type(el).__name__
    if el.id:
        label = f"{name} {el.id[0]!r}"
    elif isinstance(el, Text) and el.get_text():
        text = el.get_text()
        if len(text) > _DESCRIPTION_LENGTH:
            text = text[: _DESCRIPTION_LENGTH - 1] + "…"
        label = f"{name} {text!r}"
    else:
        label = f"{name} #{el._mid}"
    return _escape(label)


def _is_unnamed_shape(el: Element) -> bool:
    """Return whether ``el`` carries neither a text nor an ``id``."""
    return not el.id and not (isinstance(el, Text) and el.get_text())


def log_collisions(collisions: list[Collision], subject: str) -> None:
    """Log the collisions, one line each, each line opening with ``subject``."""
    for a, b, area in collisions:
        logger.warning(
            rf"[yellow b]{subject}[/yellow b] [magenta]{_describe(a)}[/magenta] "
            rf"overlaps [magenta]{_describe(b)}[/magenta] over "
            rf"{area:.2f} cm2",
            extra={"markup": True, "highlighter": None},
        )


def _prose(el: Element, out: list[Text]) -> None:
    """Collect the wrapped texts of ``el``'s subtree.

    A text carrying a ``max_width`` is a paragraph the layout wraps. Verbatim
    runs (a code block's lines) and whole equations break where they break.
    """
    if el.placement == "omitted":
        return
    if (
        isinstance(el, Text)
        and el.max_width is not None
        and not el.verbatim
        and not el.is_math_run
    ):
        out.append(el)
        return
    for child in el.children:
        _prose(child, out)


def _leaves(el: Element, out: list[Element]) -> None:
    """Collect the childless nodes of ``el``'s subtree, in source order."""
    if not el.children:
        out.append(el)
        return
    for child in el.children:
        _leaves(child, out)


def _inline_words(nodes: list[Inline], out: list[str], glued: bool) -> bool:
    """Append the words of an inline token list to ``out``; return whether the last is open.

    A word runs across nodes with no whitespace between them (``$x$:``,
    ``*word*.``), and a code or math span is one piece of the word it sits in.
    ``glued`` says whether the first piece continues the last word of ``out``;
    the return value says the same of whatever follows ``nodes``.
    """
    for node in nodes:
        match node:
            case TextRun(text):
                pieces = re.split(r"(\s+)", text)
            case Bold(children) | Italic(children):
                glued = _inline_words(children, out, glued)
                continue
            case Code(code):
                pieces = [f"`{code}`"]
            case Math(raw, _):
                pieces = [f"${raw}$"]
            case _:
                continue
        for piece in pieces:
            if not piece:
                continue
            if piece.isspace():
                glued = False
            elif glued:
                out[-1] += piece
            else:
                out.append(piece)
                glued = True
    return glued


def _words(text: Text) -> list[str]:
    """Return the words of a text, its spans included, in reading order."""
    leaves: list[Element] = []
    _leaves(text, leaves)
    words: list[str] = []
    glued = False
    for leaf in leaves:
        glued = _inline_words(parse_markup(leaf.content), words, glued)
    return words


def _has_line_break(text: Text) -> bool:
    """Return whether the text carries a line break the author wrote."""
    leaves: list[Element] = []
    _leaves(text, leaves)
    return any(
        isinstance(node, LineBreak)
        for leaf in leaves
        for node in parse_markup(leaf.content)
    )


def _drop_words(
    nodes: list[Inline], count: int, inside: bool
) -> tuple[list[Inline], int, bool]:
    """Return ``nodes`` without its last ``count`` words, the count still owed, and the cut's state.

    Words are those of :func:`_inline_words`: one running across nodes goes
    whole. ``inside`` says whether the cut coming in from the right sits inside
    a word, whose rest goes too without counting again; the third value says
    the same of the cut going out to the left. An emphasis emptied by the
    removal goes with its content, which keeps the markup balanced. A
    shortened run is cut at a word boundary, keeping the whitespace that
    separates it from the node before it.
    """
    kept: list[Inline] = []
    for node in reversed(nodes):
        if count == 0 and not inside:
            kept.append(node)
            continue
        match node:
            case TextRun(text):
                if text[-1:].isspace():
                    inside = False
                cut = len(text)
                for word in reversed(list(_WORD.finditer(text))):
                    if not inside:
                        if count == 0:
                            break
                        count -= 1
                    cut = word.start()
                    inside = cut == 0
                if cut:
                    kept.append(TextRun(text[:cut]))
            case Bold(children):
                inner, count, inside = _drop_words(children, count, inside)
                if inner:
                    kept.append(Bold(inner))
            case Italic(children):
                inner, count, inside = _drop_words(children, count, inside)
                if inner:
                    kept.append(Italic(inner))
            case Code() | Math():
                if not inside:
                    count -= 1
                inside = True
            case _:
                kept.append(node)
    kept.reverse()
    return kept, count, inside


def _without_last_words(text: Text, count: int) -> Text:
    """Return a copy of ``text`` with its last ``count`` words removed."""
    clone = text.copy()
    leaves: list[Element] = []
    _leaves(clone, leaves)
    owed = count
    inside = False
    for leaf in reversed(leaves):
        if owed == 0 and not inside:
            break
        nodes, owed, inside = _drop_words(parse_markup(leaf.content), owed, inside)
        leaf.content = inlines_to_markdown(nodes)
    return clone


def find_widows(elements: Iterable[Element], min_words: int) -> list[Widow]:
    """Return the paragraphs whose last line carries ``min_words`` words or fewer.

    Each paragraph is measured again with its last ``k`` words removed, for ``k``
    up to ``min_words``: the smallest ``k`` whose removal costs the paragraph a
    line is the number of words its last line carries. Typst breaks the lines
    both times, and every copy is measured in one pass.

    A paragraph carrying a hard line break is left out: its lines are the
    author's. So is a paragraph whose measure is under half the slide width
    (a grid column): its wrap is not steerable by rewording.
    """
    candidates: list[Text] = []
    for el in elements:
        _prose(el, candidates)
    narrow = config.slide_width / 2
    trials: list[tuple[Text, list[str], list[tuple[int, Text]]]] = []
    for text in candidates:
        words = _words(text)
        if len(words) <= min_words or _has_line_break(text) or text.max_width < narrow:
            continue
        shortened = [(k, _without_last_words(text, k)) for k in range(1, min_words + 1)]
        trials.append((text, words, shortened))
    if not trials:
        return []
    measure_all(
        [text for text, _, _ in trials]
        + [clone for _, _, shortened in trials for _, clone in shortened]
    )

    widows: list[Widow] = []
    for text, words, shortened in trials:
        lost_line = text.get_height() - _LOST_LINE_FRACTION * text.fontsize * _PT_TO_CM
        for count, clone in shortened:
            if clone.get_height() < lost_line:
                widows.append((text, count, " ".join(words[-count:])))
                break
    return widows


def log_widows(widows: list[Widow], subject: str) -> None:
    """Log one warning per widowed paragraph, each line opening with ``subject``."""
    for text, count, words in widows:
        plural = "" if count == 1 else "s"
        logger.warning(
            rf"[yellow b]{subject}[/yellow b] the last line of "
            rf"[magenta]{_describe(text)}[/magenta] carries {count} word{plural}: "
            rf"[magenta]{_escape(repr(words))}[/magenta]",
            extra={"markup": True, "highlighter": None},
        )
