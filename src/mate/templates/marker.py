"""Marker template: Drawn by hand with markers on white paper.

Every stroke is generated geometry: Bézier paths through points nudged off
their ideal place by a generator seeded with the slide's position in the deck
and the order of the strokes on it. A slide draws the same on every build.
Each slide sits in a hand-drawn frame, a title is underlined with a doubled
stroke, the items of a bullet list follow hand-drawn arrows, each item in the
next marker colour, the numbers of a numbered list are circled, and tables
and notes are boxed by hand.
Colours: ``marker.*`` (ink, paper, vermilion, teal, cobalt, ochre, plum,
highlight), with the shared names re-tinted to the same markers.
Config: ``marker.item_colors``, the palette names the list items, the title
underlines and the section numbers cycle through; ``table.*`` draws a grid.
Fonts: Shantell Sans Informal.
Directives: ``section`` opens an uncounted divider slide carrying the part's
number.
Commands: ``> note``, ``> thought``, ``> before now``.
Defines: ``background``, ``on_slide_start``, ``on_slide_arranged``,
``add_cover``, ``add_title``, ``add_footer``, ``add_table``,
``add_bullet_list``, ``add_ordered_list``, ``add_bullet_item``.
"""

from __future__ import annotations

import functools
import math

import numpy as np

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.directive import Directive
from ..core.element import Element, measure_all
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.shapes import (
    Circle,
    Close,
    CubicTo,
    Curve,
    CurveSegment,
    Ellipse,
    LineTo,
    MoveTo,
    Polygon,
)
from ..elements.spacing import VSpace
from ..elements.table import Table
from ..elements.text import Text
from ..parser.ir import BulletList, OrderedList


def _lines(value: str | list[str] | None) -> list[str]:
    """Return a cover property as its list of lines: none, one, or each item
    of a list.
    """
    if value is None:
        return []
    return [value] if isinstance(value, str) else list(value)


def _spline(points: np.ndarray) -> list[CurveSegment]:
    """Return a Catmull-Rom spline through ``points``: a ``MoveTo``, then one
    ``CubicTo`` per span, every coordinate rounded to 0.1 mm.
    """
    points = np.round(np.asarray(points, dtype=float), 3)
    n = len(points)
    segments: list[CurveSegment] = [MoveTo(tuple(points[0]))]
    for i in range(n - 1):
        p0 = points[i - 1] if i > 0 else points[i]
        p1, p2 = points[i], points[i + 1]
        p3 = points[i + 2] if i + 2 < n else points[i + 1]
        control_start = np.round(p1 + (p2 - p0) / 6, 3)
        control_end = np.round(p2 - (p3 - p1) / 6, 3)
        segments.append(CubicTo(tuple(control_start), tuple(control_end), tuple(p2)))
    return segments


def _stroke(
    start,
    end,
    rng: np.random.Generator,
    *,
    pieces: int = 2,
    wobble: float = 0.03,
    overshoot: float = 0.0,
) -> list[CurveSegment]:
    """Return one hand-drawn stroke from ``start`` to ``end``.

    The chord is cut into ``pieces`` spans (at least two) whose inner points
    move off the chord by a normal draw of deviation ``wobble`` (cm); each end
    runs past its point by up to ``overshoot``.
    """
    start, end = np.asarray(start, dtype=float), np.asarray(end, dtype=float)
    chord = end - start
    along = chord / np.hypot(*chord)
    across = np.array([-along[1], along[0]])
    start = start - along * rng.uniform(0.0, overshoot)
    end = end + along * rng.uniform(0.0, overshoot)
    fractions = np.linspace(0.0, 1.0, pieces + 1)
    offsets = rng.normal(0.0, wobble, pieces + 1)
    offsets[[0, -1]] *= 0.3
    points = start + np.outer(fractions, end - start) + np.outer(offsets, across)
    return _spline(points)


def _loop(
    center,
    rx: float,
    ry: float,
    rng: np.random.Generator,
    *,
    points: int = 7,
    wobble: float = 0.04,
    overshoot: float = 0.7,
) -> list[CurveSegment]:
    """Return a hand-drawn loop around ``center``: an ellipse of semi-axes
    ``rx`` and ``ry`` traced once and ``overshoot`` radians past its start,
    its radius drifting outward between the two ends.
    """
    angles = rng.uniform(0.0, 2 * math.pi) + np.linspace(
        0.0, 2 * math.pi + overshoot, points + 1
    )
    scale = (
        1 + rng.normal(0.0, wobble, points + 1) + np.linspace(-0.04, 0.06, points + 1)
    )
    xy = np.column_stack(
        [
            center[0] + rx * scale * np.cos(angles),
            center[1] + ry * scale * np.sin(angles),
        ]
    )
    return _spline(xy)


def _wave(
    x_start: float,
    x_end: float,
    y: float,
    rng: np.random.Generator,
    *,
    wavelength: float = 0.85,
    amplitude: float = 0.075,
) -> list[CurveSegment]:
    """Return a wavy stroke along ``y`` from ``x_start`` to ``x_end``: a spline
    through alternating crests and troughs half a ``wavelength`` apart.
    """
    count = max(2, round(2 * (x_end - x_start) / wavelength))
    xs = np.linspace(x_start, x_end, count + 1)
    xs[1:-1] += rng.normal(0.0, wavelength * 0.04, count - 1)
    signs = np.where(np.arange(count + 1) % 2 == 0, 1.0, -1.0)
    ys = y + amplitude * signs * (1 + rng.normal(0.0, 0.15, count + 1))
    ys += np.linspace(0.0, rng.uniform(-0.06, 0.06), count + 1)
    ys[0] = y
    return _spline(np.column_stack([xs, ys]))


def _arrow(start, end, rng: np.random.Generator, *, head: float, wobble: float = 0.02):
    """Return a hand-drawn arrow from ``start`` to ``end``: the shaft, then the
    two strokes of an open head ``head`` cm long, as subpaths of one path.
    """
    segments = _stroke(start, end, rng, wobble=wobble)
    tip = np.asarray(segments[-1].point, dtype=float)
    direction = tip - np.asarray(segments[-1].control_end, dtype=float)
    heading = math.atan2(direction[1], direction[0])
    wings = []
    for side in (1, -1):
        angle = heading + math.pi - side * math.radians(rng.uniform(26, 34))
        length = head * rng.uniform(0.85, 1.1)
        wings.append(
            tuple(
                np.round(tip + length * np.array([math.cos(angle), math.sin(angle)]), 3)
            )
        )
    segments += [MoveTo(wings[0]), LineTo(tuple(tip)), LineTo(wings[1])]
    return segments


def _hand_rectangle(
    left: float,
    top: float,
    right: float,
    bottom: float,
    rng: np.random.Generator,
    *,
    overshoot: float = 0.14,
    wobble: float = 0.025,
) -> list[CurveSegment]:
    """Return a rectangle drawn as four strokes, one per side, whose ends cross
    at the corners.
    """
    corners = np.array([(left, top), (right, top), (right, bottom), (left, bottom)])
    corners = corners + rng.normal(0.0, 0.025, corners.shape)
    pieces = [
        max(2, round(abs(right - left) / 5)),
        max(2, round(abs(top - bottom) / 5)),
    ]
    segments: list[CurveSegment] = []
    for index in range(4):
        segments += _stroke(
            corners[index],
            corners[(index + 1) % 4],
            rng,
            pieces=pieces[index % 2],
            wobble=wobble,
            overshoot=overshoot,
        )
    return segments


def _outline_points(
    width: float,
    height: float,
    count: int,
    *,
    exponent: float,
    start: float = 0.0,
    sweep: float = 2 * math.pi,
) -> np.ndarray:
    """Return ``count + 1`` points evenly spaced along a superellipse that fills
    a ``width`` x ``height`` box centred on the origin, from the angle
    ``start`` through ``sweep`` radians counterclockwise.
    """
    t = np.linspace(start, start + sweep, 240)
    cos, sin = np.cos(t), np.sin(t)
    x = width / 2 * np.sign(cos) * np.abs(cos) ** (2 / exponent)
    y = height / 2 * np.sign(sin) * np.abs(sin) ** (2 / exponent)
    arc = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    targets = np.linspace(0.0, arc[-1], count + 1)
    return np.column_stack([np.interp(targets, arc, x), np.interp(targets, arc, y)])


def _cloud(width: float, height: float, rng: np.random.Generator) -> list[CurveSegment]:
    """Return a closed cloud outline: scallops bulging outward along a rounded
    ``width`` x ``height`` box centred on the origin.
    """
    count = max(9, round((width + height) * 2 / 0.62))
    points = _outline_points(width, height, count, exponent=5)
    points[:-1] += rng.normal(0.0, 0.025, (count, 2))
    points[-1] = points[0]
    points = np.round(points, 3)
    segments: list[CurveSegment] = [MoveTo(tuple(points[0]))]
    for a, b in zip(points[:-1], points[1:]):
        chord = b - a
        outward = np.array([chord[1], -chord[0]])
        depth = rng.uniform(0.4, 0.6)
        segments.append(
            CubicTo(
                tuple(np.round(a + outward * depth, 3)),
                tuple(np.round(b + outward * depth, 3)),
                tuple(b),
            )
        )
    segments.append(Close())
    return segments


def _speech_bubble(
    width: float, height: float, tail_tip, rng: np.random.Generator
) -> list[CurveSegment]:
    """Return a speech bubble: a rounded ``width`` x ``height`` box centred on
    the origin, open on its left side where two strokes run out to
    ``tail_tip``.
    """
    count = max(8, round((width + height) * 2 / 1.1))
    opening = 0.035
    points = _outline_points(
        width,
        height,
        count,
        exponent=6,
        start=math.pi + opening,
        sweep=2 * math.pi - 2 * opening,
    )
    points[1:-1] += rng.normal(0.0, 0.03, (count - 1, 2))
    segments = _spline(points)
    tip = tuple(np.round(np.asarray(tail_tip, dtype=float), 3))
    segments += [LineTo(tip), LineTo(segments[0].point)]
    return segments


def _stick_figure(
    head_center, rng: np.random.Generator, *, mood: str, color: str, stroke_width: float
) -> list[Element]:
    """Return a stick figure whose head sits on ``head_center``.

    ``mood`` is ``"puzzled"`` (flat mouth, arms down), ``"happy"`` (smile,
    arms down) or ``"waving"`` (smile, one arm up).
    """
    x, y = head_center
    radius = 0.3
    style = {
        "stroke_color": color,
        "stroke_width": stroke_width,
        "stroke_cap": "round",
        "stroke_join": "round",
    }
    head = _loop((x, y), radius, radius * 1.05, rng, points=6, overshoot=0.5)
    if mood == "puzzled":
        mouth = _stroke((x - 0.11, y - 0.13), (x + 0.12, y - 0.1), rng, wobble=0.01)
    else:
        mouth = [
            MoveTo((x - 0.14, y - 0.07)),
            CubicTo((x - 0.08, y - 0.2), (x + 0.08, y - 0.2), (x + 0.14, y - 0.07)),
        ]
    neck = (x, y - radius - 0.03)
    hip = (x + rng.normal(0.0, 0.03), y - 1.2)
    shoulder = (x, y - 0.6)
    limbs = _stroke(neck, hip, rng, wobble=0.02)
    limbs += _stroke(shoulder, (x - 0.48, y - 0.98), rng, wobble=0.02)
    if mood == "waving":
        limbs += _stroke(shoulder, (x + 0.5, y - 0.18), rng, wobble=0.02)
        for angle in (20, 50):
            direction = np.array(
                [math.cos(math.radians(angle)), math.sin(math.radians(angle))]
            )
            hand = np.array([x + 0.5, y - 0.18])
            limbs += _stroke(
                hand + 0.16 * direction, hand + 0.32 * direction, rng, wobble=0.0
            )
    else:
        limbs += _stroke(shoulder, (x + 0.48, y - 0.98), rng, wobble=0.02)
    limbs += _stroke(hip, (x - 0.36, y - 1.9), rng, wobble=0.02)
    limbs += _stroke(hip, (x + 0.38, y - 1.9), rng, wobble=0.02)
    eyes = [
        Circle(0.035, pos=(x + dx, y + 0.06), fill_color=color) for dx in (-0.11, 0.11)
    ]
    return [Curve(head + mouth, **style), Curve(limbs, **style), *eyes]


def _marker_stroke(color: str, stroke_width: float) -> dict:
    """Return the stroke fields of a marker line in ``color``."""
    return {
        "stroke_color": color,
        "stroke_width": stroke_width,
        "stroke_cap": "round",
        "stroke_join": "round",
    }


class MarkerTable(Table):
    """A :class:`Table` whose rules are drawn by hand.

    Each rule is a stroke whose ends run a little past the table, and the
    frame of ``"grid"`` is four strokes crossing at the corners.

    Parameters
    ----------
    rows, column_align, rules, ...
        See :class:`~mate.elements.table.Table`.
    """

    def build_rules(self) -> list[Element]:
        if self.rules == "none":
            return []
        width = self.column_edges[-1]
        bottom = self.row_edges[-1]
        rng = np.random.default_rng(
            (len(self.cells), len(self.column_edges), round(width * 10))
        )
        outer = _marker_stroke(self.rule_color, self.outer_rule_width)
        inner = _marker_stroke(self.rule_color, self.inner_rule_width)
        pieces = max(2, round(width / 4))
        members: list[Element] = []
        for index in range(1, len(self.cells)):
            under_header = self.header and index == 1
            if self.rules == "horizontal" and not under_header:
                continue
            y = self.row_edges[index]
            rule = Curve(
                _stroke(
                    (0.0, y),
                    (width, y),
                    rng,
                    pieces=pieces,
                    wobble=0.02,
                    overshoot=0.06,
                ),
                **inner,
            )
            members.append(rule)
            owner = index - 1 if under_header else index
            self.reveal_segments[self.row_segments[owner]].append(rule)
        if self.rules != "grid":
            for y in (0.0, bottom):
                members.append(
                    Curve(
                        _stroke(
                            (0.0, y),
                            (width, y),
                            rng,
                            pieces=pieces,
                            wobble=0.025,
                            overshoot=0.08,
                        ),
                        **outer,
                    )
                )
            return members

        start = 0
        for index in range(1, len(self.cells) + 1):
            segment = self.row_segments[start]
            if index < len(self.cells) and self.row_segments[index] == segment:
                continue
            for x in self.column_edges[1:-1]:
                rule = Curve(
                    _stroke(
                        (x, self.row_edges[start]),
                        (x, self.row_edges[index]),
                        rng,
                        wobble=0.02,
                    ),
                    **inner,
                )
                members.append(rule)
                self.reveal_segments[segment].append(rule)
            start = index
        members.append(
            Curve(
                _hand_rectangle(0.0, 0.0, width, bottom, rng, overshoot=0.08), **outer
            )
        )
        return members


class PresentationTemplate(PresentationTemplateBase):
    frame_inset = 0.32  # distance from the slide edge to the hand-drawn frame
    frame_variants = 4  # distinct frames the slides take in turn
    cover_title_height = 3.0  # height the cover title shrinks to fit in
    section_name_height = 2.4  # height a section name shrinks to fit in
    fonts = ["Shantell Sans Informal"]
    directive_properties = {
        "section": "open a divider slide for the next part of the talk",
    }

    commands = {
        "note": "a text boxed by hand over a highlighter wash",
        "thought": "a text in a thought cloud",
        "before_now": "two panels joined by an arrow: a before and a now",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#1f2230",
                "darkest_gray": "#2b2e3b",
                "darker_gray": "#3b3e4b",
                "dark_gray": "#5a5d69",
                "gray": "#a9abb3",
                "lighter_gray": "#dcdde1",
                "lightest_gray": "#eeeef0",
                "white": "#ffffff",
                "red": "#e0462c",
                "orange": "#e07a1f",
                "yellow": "#cf9a0a",
                "green": "#2f8f4e",
                "aqua": "#0d8a80",
                "blue": "#2c50c2",
                "purple": "#8a3a8e",
                "marker.ink": "#1f2230",
                "marker.paper": "#ffffff",
                "marker.vermilion": "#e0462c",
                "marker.teal": "#0d8a80",
                "marker.cobalt": "#2c50c2",
                "marker.ochre": "#cf8a0a",
                "marker.plum": "#8a3a8e",
                "marker.highlight": "#ffe66b",
            }
        )

        font = "Shantell Sans Informal"
        config.set_multiple(
            {
                "marker.item_colors": [
                    "marker.vermilion",
                    "marker.teal",
                    "marker.cobalt",
                    "marker.ochre",
                    "marker.plum",
                ],
                "text.font": font,
                "text.fontsize": 14.0,
                "text.color": "marker.ink",
                "title.font": font,
                "title.fontweight": 500,
                "title.fontsize": 24.0,
                "title.color": "marker.ink",
                "subtitle.font": font,
                "subtitle.fontsize": 14.0,
                "subtitle.color": "dark_gray",
                "h3.font": font,
                "h3.fontweight": 500,
                "h3.fontsize": 17.0,
                "h3.color": "marker.ink",
                "h4.font": font,
                "h4.fontweight": 500,
                "h4.fontsize": 15.0,
                "h4.color": "marker.ink",
                "h5.font": font,
                "h5.fontweight": 500,
                "h5.fontsize": 14.0,
                "h5.color": "marker.ink",
                "h6.font": font,
                "h6.fontweight": 500,
                "h6.fontsize": 14.0,
                "h6.color": "dark_gray",
                "cover.title.font": font,
                "cover.title.fontweight": 500,
                "cover.title.fontsize": 36.0,
                "cover.title.color": "marker.ink",
                "cover.subtitle.font": font,
                "cover.subtitle.fontsize": 16.0,
                "cover.subtitle.color": "marker.teal",
                "cover.author.font": font,
                "cover.author.fontsize": 13.0,
                "cover.author.color": "marker.ink",
                "footer.font": font,
                "footer.fontsize": 11.0,
                "footer.color": "marker.ink",
                "list.bullet.symbols": ["hand_arrow", "hand_dash", "hand_dash"],
                "list.bullet.scale": 1.9,
                "list.bullet.gap": 0.25,
                "text.line_gap": 0.2,
                "region.content.arrange_gap": 0.32,
                "table.header_fontweight": 500,
                "table.header_color": "marker.teal",
                "table.rules": "grid",
                "table.rule_color": "marker.ink",
                "table.outer_rule_width": 0.045,
                "table.inner_rule_width": 0.03,
                "table.padding_x": 0.25,
                "table.padding_y": 0.22,
                "table.fontsize": 12.0,
            }
        )

        self.bullet_symbols["hand_arrow"] = self._bullet_hand_arrow
        self.bullet_symbols["hand_dash"] = self._bullet_hand_dash
        self._section_count = 0
        self._stroke_draws = 0
        self._item_colors_active = False
        self._numbers_active = False
        self._item_count = 0
        self._underlined_title: Text | None = None

    def setup_layout(self) -> None:
        for name in ("title", "content"):
            self.layout.get(name).adjust_borders(left=-0.3, right=-0.3)
        title_region = self.layout.get("title")
        title_region.adjust_borders(top=-0.75, bottom=0.35)
        title_region.set_anchor_default("top-left")
        self.layout.get("content").adjust_borders(top=-0.35)

    def on_slide_start(self) -> None:
        """Reset the stroke count and the underlined title of the new slide."""
        self._stroke_draws = 0
        self._underlined_title = None

    def on_slide_arranged(self) -> None:
        """Draw the doubled underline under the arranged slide title."""
        if self._underlined_title is None:
            return
        x, y, width, height = self._underlined_title.get_bbox()
        underline = self._double_underline(width)
        underline.shift((x - width / 2, y - height / 2 - 0.25))
        self.current_slide.add(underline)

    # --- Strokes ------------------------------------------------------------
    def _next_rng(self) -> np.random.Generator:
        """Return the generator of the next group of strokes on the current slide.

        Seeded by the slide's position in the deck and the count of stroke
        groups drawn on it before: a slide draws the same on every build.
        """
        self._stroke_draws += 1
        return np.random.default_rng((len(self.slides), self._stroke_draws))

    def _marker_color(self, index: int) -> str:
        """Return the ``index``-th colour of ``marker.item_colors``, cycling."""
        colors = config.get("marker.item_colors")
        return colors[index % len(colors)]

    def _bullet_hand_arrow(self, size: float, color: str) -> Curve:
        """Build a hand-drawn arrow ``size`` cm long, pointing right."""
        rng = self._next_rng()
        start = (-size / 2, rng.normal(0.0, size * 0.04))
        end = (size / 2 - size * 0.04, rng.normal(0.0, size * 0.04))
        return Curve(
            _arrow(start, end, rng, head=size * 0.42, wobble=size * 0.04),
            **_marker_stroke(color, 0.05),
        )

    def _bullet_hand_dash(self, size: float, color: str) -> Curve:
        """Build a short hand-drawn dash, half of ``size`` long."""
        rng = self._next_rng()
        return Curve(
            _stroke((-size / 4, 0.0), (size / 4, size * 0.05), rng, wobble=size * 0.03),
            **_marker_stroke(color, 0.05),
        )

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return a copy of the hand-drawn frame the current slide takes."""
        return self._frame(len(self.slides) % self.frame_variants).copy()

    @functools.cache
    def _frame(self, variant: int) -> Group:
        """Return one variant of the frame: four strokes along the slide's
        edges, crossing at the corners.
        """
        W, H = config.slide_width, config.slide_height
        inset = self.frame_inset
        rng = np.random.default_rng((7, variant))
        frame = Curve(
            _hand_rectangle(
                -W / 2 + inset,
                H / 2 - inset,
                W / 2 - inset,
                -H / 2 + inset,
                rng,
                overshoot=0.22,
                wobble=0.06,
            ),
            **_marker_stroke("marker.ink", 0.045),
        )
        return Group(children=[frame])

    # --- Cover and sections -------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the title over a wavy underline with three rays
        before its first line, the subtitle, an arrow pointing at the author
        and date, and a waving figure (the logos in its place when given).
        """
        W, H = config.slide_width, config.slide_height
        left_x = -W / 2 + 1.5
        rng = self._next_rng()

        title_el = Text(
            title,
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            max_width=W * 0.64,
        )
        subtitle_els = [
            Text(
                line,
                font=config.get("cover.subtitle.font"),
                fontsize=config.get("cover.subtitle.fontsize"),
                weight=config.get("cover.subtitle.fontweight"),
                fill_color=config.get("cover.subtitle.color"),
                max_width=W * 0.64,
            )
            for line in _lines(props.get("subtitle"))
        ]
        measure_all([title_el, *subtitle_els])
        self.fit_text_height([title_el], self.cover_title_height)

        stack: list[Element] = [
            title_el,
            VSpace(0.32),
            Curve(
                _wave(0.0, title_el.get_width(), 0.0, rng),
                **_marker_stroke("marker.vermilion", 0.075),
            ),
        ]
        if subtitle_els:
            stack += [VSpace(0.4), *subtitle_els]
        arrange(stack, pos=(left_x, 0.75), anchor="center-left", gap=0.12)

        left, top = title_el.get_anchor_point("top-left")
        first_line_y = top - config.get("cover.title.fontsize") * 0.0125
        rays = []
        for angle in (145, 180, 215):
            direction = np.array(
                [math.cos(math.radians(angle)), math.sin(math.radians(angle))]
            )
            origin = np.array([left - 0.2, first_line_y])
            rays += _stroke(
                origin + 0.2 * direction, origin + 0.7 * direction, rng, wobble=0.01
            )
        elements: list[Element] = [
            *stack,
            Curve(rays, **_marker_stroke("marker.ochre", 0.07)),
        ]

        meta = [", ".join(_lines(props.get(key))) for key in ("author", "date")]
        meta = [part for part in meta if part]
        if meta:
            meta_y = -H / 2 + 1.25 + 0.55 * (len(meta) - 1)
            elements.append(
                Curve(
                    _arrow(
                        (left_x, meta_y), (left_x + 0.75, meta_y + 0.03), rng, head=0.25
                    ),
                    **_marker_stroke("marker.ink", 0.05),
                )
            )
            for index, line in enumerate(meta):
                elements.append(
                    Text(
                        line,
                        font=config.get("cover.author.font"),
                        fontsize=config.get("cover.author.fontsize")
                        * (1 - 0.12 * index),
                        weight=config.get("cover.author.fontweight"),
                        fill_color=config.get("cover.author.color")
                        if index == 0
                        else "dark_gray",
                        max_width=W / 2 - 1.0 - (left_x + 1.05),
                        pos=(left_x + 1.05, meta_y - 0.55 * index),
                        anchor="center-left",
                    )
                )

        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices((left_x, H / 2 - 1.0), (-left_x, -H / 2 + 1.0))
            elements += self.cover_logos(logos, frame)
        else:
            elements += _stick_figure(
                (W / 2 - 1.9, -0.5),
                rng,
                mood="waving",
                color="marker.ink",
                stroke_width=0.05,
            )

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    def on_directive(self, directive: Directive) -> None:
        """Open a divider slide on ``section:``, then run the base directive
        handling.
        """
        section = directive.get("section")
        if section is not None:
            self._section_count += 1
            self.new_slide(counted=False)
            self._add_section_divider(str(section))
            self.end_slide()
        super().on_directive(directive)

    def _add_section_divider(self, section: str) -> Group:
        """Build a divider: the part's number circled in its marker colour, and
        the section name beside it over a wavy underline.
        """
        W = config.slide_width
        rng = self._next_rng()
        color = self._marker_color(self._section_count - 1)
        center = (-W / 2 + 2.7, 0.2)
        numeral = Text(
            str(self._section_count),
            font=config.get("title.font"),
            fontsize=60,
            weight=500,
            fill_color=color,
            pos=center,
        )
        circle = Curve(
            _loop(center, 1.05, 1.0, rng, points=8, wobble=0.03),
            **_marker_stroke(color, 0.075),
        )
        name_x = center[0] + 1.75
        name = Text(
            section,
            font=config.get("title.font"),
            fontsize=30,
            weight=config.get("title.fontweight"),
            fill_color=config.get("title.color"),
            max_width=W / 2 - 1.1 - name_x,
            pos=(name_x, center[1] + 0.2),
            anchor="center-left",
        )
        self.fit_text_height([name], self.section_name_height)
        name_bottom = name.get_anchor_point("bottom-left")[1]
        underline = Curve(
            _wave(name_x, name_x + name.get_width(), name_bottom - 0.4, rng),
            **_marker_stroke(color, 0.075),
        )
        members = Group(children=[circle, numeral, name, underline])
        self.current_slide.add(members)
        return members

    # --- Title --------------------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title, room for the doubled underline
        :meth:`on_slide_arranged` draws under it, then the subtitle.
        """
        slide = self.current_slide
        title_region = self.layout.get("title")

        members = Group()

        if slide.title is not None:
            title_width = config.get("title.max_width")
            if title_width is None:
                title_width = title_region.width
            title = Text(
                slide.title,
                font=config.get("title.font"),
                fontsize=config.get("title.fontsize"),
                weight=config.get("title.fontweight"),
                fill_color=config.get("title.color"),
                max_width=title_width,
                line_gap=0.18,
            )
            title_region.add(title)
            title_region.add(VSpace(0.58))
            members.add(title)
            self._underlined_title = title

        if slide.subtitle is not None:
            subtitle_width = config.get("subtitle.max_width")
            if subtitle_width is None:
                subtitle_width = title_region.width
            subtitle = Text(
                slide.subtitle,
                font=config.get("subtitle.font"),
                fontsize=config.get("subtitle.fontsize"),
                weight=config.get("subtitle.fontweight"),
                fill_color=config.get("subtitle.color"),
                max_width=subtitle_width,
            )
            title_region.add(subtitle)
            members.add(subtitle)

        slide.add(members)
        return members

    def _double_underline(self, width: float) -> Curve:
        """Return two quick strokes ``width`` cm long from the origin, the
        second shorter and lower, in the slide's marker colour.
        """
        rng = self._next_rng()
        pieces = max(2, round(width / 4))
        first = _stroke(
            (0.0, 0.0),
            (width, rng.uniform(0.0, 0.06)),
            rng,
            pieces=pieces,
            wobble=0.025,
        )
        second = _stroke(
            (width * 0.06, -0.13),
            (width * rng.uniform(0.8, 0.92), -0.11),
            rng,
            pieces=pieces,
            wobble=0.025,
        )
        return Curve(
            first + second,
            **_marker_stroke(self._marker_color(len(self.slides) - 1), 0.06),
        )

    # --- Footer -------------------------------------------------------------
    def add_footer(self, show_total: bool = False) -> Group:
        """Build the page number, circled by hand on a paper disc that breaks
        the frame's bottom stroke near its right end.
        """
        W, H = config.slide_width, config.slide_height
        number = self.current_slide.number
        if show_total and self.total_slides is None:
            raise ValueError(
                "add_footer(show_total=True) needs a declared total in the presentation"
            )
        label = f"{number}/{self.total_slides}" if show_total else str(number)

        center = (W / 2 - 1.3, -H / 2 + self.frame_inset)
        rx = 0.2 + 0.1 * len(label)
        rng = np.random.default_rng((number, len(label)))
        members = Group(
            children=[
                Ellipse(2 * rx, 0.56, pos=center, fill_color="marker.paper"),
                Curve(
                    _loop(center, rx, 0.27, rng, points=6, overshoot=0.5),
                    **_marker_stroke(config.get("footer.color"), 0.04),
                ),
                Text(
                    label,
                    font=config.get("footer.font"),
                    fontsize=config.get("footer.fontsize"),
                    weight=config.get("footer.fontweight"),
                    fill_color=config.get("footer.color"),
                    pos=center,
                ),
            ]
        )
        return members

    # --- Lists --------------------------------------------------------------
    def add_bullet_list(self, block: BulletList) -> None:
        """Render a bullet list whose top-level items cycle through
        ``marker.item_colors``.
        """
        top_level = self.list_level == 0
        if top_level:
            self._item_colors_active = True
            self._item_count = 0
        super().add_bullet_list(block)
        if top_level:
            self._item_colors_active = False

    def add_ordered_list(self, block: OrderedList) -> None:
        """Render a numbered list whose top-level numbers are circled by hand,
        each in the next colour of ``marker.item_colors``.
        """
        top_level = self.list_level == 0
        if top_level:
            self._numbers_active = True
            self._item_count = 0
        self.list_level += 1
        for number, item in enumerate(block.items, start=block.start):
            self.add_list_item(
                item,
                symbol=Text(str(number), weight=500),
                spacing=config.get("list.bullet.gap") + 0.18,
            )
        self.list_level -= 1
        if top_level:
            self._numbers_active = False

    def add_bullet_item(
        self,
        text: str,
        *,
        symbol=None,
        spacing: float | None = None,
        region: str = "active",
        color: str | None = None,
        **text_kwargs,
    ) -> Group:
        """Add one bullet item. A top-level item of a bullet list takes the
        next colour of ``marker.item_colors`` for its text; the number of a
        top-level item of a numbered list takes it, inside a hand-drawn loop.
        """
        top_level = self.list_level == 1
        if self._item_colors_active and top_level:
            text_kwargs.setdefault("fill_color", self._marker_color(self._item_count))
            self._item_count += 1
        numbered = self._numbers_active and top_level
        if numbered:
            color = self._marker_color(self._item_count)
            self._item_count += 1
        item = super().add_bullet_item(
            text,
            symbol=symbol,
            spacing=spacing,
            region=region,
            color=color,
            **text_kwargs,
        )
        if numbered:
            number = item.children[0]
            cap_height = self.cap_height()
            item.add(
                Curve(
                    _loop(
                        number.pos,
                        number.get_width() / 2 + 0.14,
                        cap_height * 0.85,
                        self._next_rng(),
                        points=6,
                        overshoot=0.5,
                    ),
                    **_marker_stroke(color, 0.035),
                )
            )
        return item

    # --- Table --------------------------------------------------------------
    def add_table(
        self,
        rows: list | str,
        options: str = "",
        region: str = "active",
        **table_kwargs,
    ) -> Table:
        """Create a :class:`MarkerTable` and add it to a region and the slide.

        ``options`` is a table fence's verbatim property text; see
        :meth:`resolve_table_options`.
        """
        target_region, kwargs = self.resolve_table_options(
            options, region, table_kwargs, MarkerTable
        )
        el = MarkerTable(rows, **kwargs)
        el.indent = self.content_indent
        self.current_slide.add(el)
        target_region.add(el)
        return el

    # --- Notes and bubbles --------------------------------------------------
    def _body_text(self, text: str, max_width: float, **text_kwargs) -> Text:
        """Return ``text`` in the body role, wrapped at ``max_width``, its
        top-left corner on the origin.
        """
        return Text(
            text,
            font=config.get("text.font"),
            fontsize=config.get("text.fontsize"),
            weight=config.get("text.fontweight"),
            max_width=max_width,
            line_gap=config.get("text.line_gap"),
            pos=(0.0, 0.0),
            anchor="top-left",
            **text_kwargs,
        )

    def _stack_member(self, members: Group, region: str) -> Group:
        """Add ``members`` to the slide and to the stack of ``region``, at the
        ambient indent.
        """
        members.indent = self.content_indent
        self.current_slide.add(members)
        self.resolve_region(region).add(members)
        return members

    def note(
        self, text: str, region: str = "active", stroke_color: str = "marker.ink"
    ) -> Group:
        """Add ``text`` boxed by hand over a highlighter wash, hugging the text.

        ``stroke_color`` draws the box (palette name or hex).
        """
        target_region = self.resolve_region(region)
        padding = 0.45
        label = self._body_text(
            text, target_region.width - self.content_indent - 2 * padding
        )
        width, height = (
            label.get_width() + 2 * padding,
            label.get_height() + 2 * padding,
        )
        label.shift((padding, -padding))
        rng = self._next_rng()
        wash = np.array(
            [
                (0.12, -0.05),
                (width - 0.05, -0.12),
                (width - 0.12, -height + 0.04),
                (0.04, -height + 0.12),
            ]
        ) + rng.normal(0.0, 0.05, (4, 2))
        members = Group(
            children=[
                Polygon(
                    [tuple(point) for point in np.round(wash, 3)],
                    fill_color="marker.highlight",
                    fill_opacity=0.7,
                ),
                Curve(
                    _hand_rectangle(0.14, -0.14, width - 0.14, -height + 0.14, rng),
                    **_marker_stroke(stroke_color, 0.045),
                ),
                label,
            ]
        )
        return self._stack_member(members, region)

    def thought(self, text: str, region: str = "active") -> Group:
        """Add ``text`` in a thought cloud whose trail of bubbles runs down to
        the left.
        """
        target_region = self.resolve_region(region)
        padding = 0.42
        trail = 1.0
        label = self._body_text(
            text, target_region.width - self.content_indent - 2 * padding - trail - 0.4
        )
        rng = self._next_rng()
        members = Group(
            children=self._cloud_around(label, padding, rng, origin=(trail, 0.0))
        )
        height = label.get_height() + 2 * padding
        for (dx, dy), radius in (
            ((0.75, -0.9), 0.13),
            ((0.38, -1.15), 0.09),
            ((0.1, -1.32), 0.06),
        ):
            members.add(
                Circle(
                    radius,
                    pos=(dx, -height + dy + 0.9),
                    fill_opacity=0,
                    **_marker_stroke("marker.ink", 0.04),
                )
            )
        return self._stack_member(members, region)

    def _cloud_around(
        self, label: Text, padding: float, rng: np.random.Generator, *, origin
    ) -> list[Element]:
        """Move ``label`` inside a cloud whose inner box has its top-left corner
        on ``origin``, and return the cloud and the label.
        """
        width = label.get_width() + 2 * padding
        height = label.get_height() + 2 * padding
        label.shift((origin[0] + padding, origin[1] - padding))
        cloud = Curve(
            _cloud(width, height, rng),
            fill_opacity=0,
            **_marker_stroke("marker.ink", 0.04),
        )
        cloud.shift((origin[0] + width / 2, origin[1] - height / 2))
        return [cloud, label]

    def before_now(
        self,
        before: str,
        now: str,
        labels: tuple[str, str] = ("before:", "now:"),
        region: str = "active",
    ) -> Group:
        """Add two panels side by side, joined by an arrow: a puzzled figure
        thinking ``before`` in a cloud, then a happy one saying ``now`` in a
        speech bubble, each under its label from ``labels``.
        """
        target_region = self.resolve_region(region)
        rng = self._next_rng()
        total_width = target_region.width - self.content_indent
        middle = 1.3
        panel_width = (total_width - middle) / 2
        figure_width = 1.35
        padding = 0.3
        bubble_width = panel_width - figure_width - 0.35
        label_size = config.get("text.fontsize") * 1.15

        label_els = [
            Text(
                label,
                font=config.get("text.font"),
                fontsize=label_size,
                weight=500,
                fill_color=self._marker_color(index * 2 + 4),
                pos=(index * (panel_width + middle), 0.0),
                anchor="top-left",
            )
            for index, label in enumerate(labels)
        ]
        texts = [
            self._body_text(body, bubble_width - 2 * padding - 0.4)
            for body in (before, now)
        ]
        measure_all(label_els + texts)

        elements: list[Element] = list(label_els)
        bubble_top = -label_els[0].get_height() - 0.55
        head_y = bubble_top - 0.55
        for index, label_text in enumerate(texts):
            panel_x = index * (panel_width + middle)
            head = (panel_x + 0.55, head_y)
            elements += _stick_figure(
                head,
                rng,
                mood=("puzzled", "happy")[index],
                color="marker.ink",
                stroke_width=0.045,
            )
            bubble_x = panel_x + figure_width
            if index == 0:
                elements += self._cloud_around(
                    label_text, padding, rng, origin=(bubble_x + 0.15, bubble_top)
                )
                for (dx, dy), radius in (((0.95, 0.05), 0.04), ((1.08, 0.2), 0.055)):
                    elements.append(
                        Circle(
                            radius,
                            pos=(panel_x + dx, head_y + dy),
                            fill_opacity=0,
                            **_marker_stroke("marker.ink", 0.035),
                        )
                    )
            else:
                width = label_text.get_width() + 2 * padding
                height = label_text.get_height() + 2 * padding
                left = bubble_x + 0.3
                label_text.shift((left + padding, bubble_top - padding))
                bubble = Curve(
                    _speech_bubble(
                        width, height, (-width / 2 - 0.42, -height / 2 + 0.12), rng
                    ),
                    **_marker_stroke("marker.ink", 0.04),
                )
                bubble.shift((left + width / 2, bubble_top - height / 2))
                elements += [bubble, label_text]

        arrow_y = head_y - 0.4
        elements.append(
            Curve(
                _arrow(
                    (panel_width + 0.2, arrow_y),
                    (panel_width + middle - 0.25, arrow_y + 0.05),
                    rng,
                    head=0.3,
                    wobble=0.04,
                ),
                **_marker_stroke("marker.ink", 0.06),
            )
        )
        return self._stack_member(Group(children=elements), region)
