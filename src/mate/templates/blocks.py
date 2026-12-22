"""Blocks template: Cream page with toy building blocks.

A warm paper page decorated with flat toy building blocks (arches, half discs,
roofs, ramps, steps, round-topped towers, balls) stacked into small
constructions. Every construction is drawn from the same few piece builders and
varies with the slide index and ``blocks.seed``: a skyline along the bottom of
a cover, one large construction beside the title of a section slide, small
pieces in the corners of a content slide.
Colours: full palette, re-tinted warm, + ``blocks.*`` (paper, the page;
paint_1, paint_2, paint_3, the painted blocks in teal, tangerine and lilac,
teal also on the subtitle, the section eyebrow and the table header,
tangerine on the section number; wood, the unpainted blocks and the
page-number block).
Config: ``blocks.seed`` reshuffles every construction of the deck.
Directives: ``section`` opens a section slide and sets the running section
printed above every later title; ``blocks`` sets the decoration of the content
slides that follow (``corner``, ``tower``, ``none``).
Commands: ``> blocks : "tower"`` sets the decoration of the current slide
alone, as its first line.
Fences: ``markdown items`` sets two to four ``###``-headed columns side by
side, a block above each.
Fonts: Bowlby One SC for titles and headings, Nunito for the rest.
Footer: the page number on a wooden block standing on the bottom edge.
Defines: ``background``, ``add_cover``, ``add_title``, ``add_footer``,
``on_directive``, ``on_slide_start``, ``on_slide_arranged``, ``blocks``,
``add_items``.
"""

from __future__ import annotations

import math

import numpy as np

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.authoring import eval_props
from ..core.directive import Directive
from ..core.drawable import Drawable
from ..core.element import measure_all, union_bbox
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.shapes import (
    Circle,
    Close,
    CubicTo,
    Curve,
    LineTo,
    MoveTo,
    Polygon,
    Rectangle,
)
from ..elements.spacing import VSpace
from ..elements.text import Text
from ..parser.ir import Block, Heading
from ..parser.serialize import inlines_to_markdown

_PAINTS = ("blocks.paint_1", "blocks.paint_2", "blocks.paint_3", "blocks.wood")
_SOFT_EDGE = 0.07  # width of the same-colour stroke that rounds a piece's corners
_CORNER_RADIUS = 0.05
_ARRANGEMENTS = ("corner", "tower", "none")
_COVER_SKYLINE_LOW = 1.6  # height of the cover skyline under the text
_COVER_TEXT_SHARE = (
    0.62  # share of the slide width, from the left edge, the cover text spans
)

# Height of each piece kind as a multiple of its width: a (low, high) range
# drawn from uniformly.
_BASE_KINDS = {"block": (0.45, 0.9), "arch": (0.5, 0.72), "pillars": (0.6, 0.95)}
_MIDDLE_KINDS = {"block": (0.3, 0.75), "arch": (0.5, 0.7)}
_TOP_KINDS = {
    "roof": (0.45, 0.75),
    "half_disc": (0.5, 0.5),
    "round_top": (1.0, 1.45),
    "disc": (1.0, 1.0),
    "ramp": (0.55, 0.9),
    "steps": (0.6, 0.9),
    "column": (1.5, 2.2),
}
_GROUND_ROW_KINDS = ("block", "half_disc", "roof", "round_top", "arch", "disc", "steps")
_GLYPH_KINDS = (
    "arch",
    "half_disc",
    "roof",
    "round_top",
    "disc",
    "steps",
    "ramp",
    "block",
)


def _soft(color: str) -> dict:
    # Fill plus a same-colour round-joined stroke: the corners of a polygon or
    # a path come out slightly rounded.
    return {
        "fill_color": color,
        "stroke_color": color,
        "stroke_width": _SOFT_EDGE,
        "stroke_join": "round",
    }


def _arc(cx: float, cy: float, r: float, start: float, end: float) -> list[CubicTo]:
    # Cubic Bézier segments of the circular arc from angle ``start`` to ``end``
    # (degrees, counterclockwise), at most a quarter turn each.
    count = max(1, math.ceil(abs(end - start) / 90))
    step = math.radians(end - start) / count
    k = 4 / 3 * math.tan(step / 4) * r
    segments = []
    for i in range(count):
        a0 = math.radians(start) + i * step
        a1 = a0 + step
        x0, y0 = cx + r * math.cos(a0), cy + r * math.sin(a0)
        x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
        segments.append(
            CubicTo(
                (x0 - k * math.sin(a0), y0 + k * math.cos(a0)),
                (x1 + k * math.sin(a1), y1 - k * math.cos(a1)),
                (x1, y1),
            )
        )
    return segments


def _block(x: float, y: float, w: float, h: float, color: str) -> Rectangle:
    return Rectangle(
        w,
        h,
        pos=(x, y),
        anchor="bottom-left",
        corner_radius=_CORNER_RADIUS,
        fill_color=color,
    )


def _arch(x: float, y: float, w: float, h: float, color: str) -> Curve:
    # A block with a round-headed opening cut out of its bottom edge.
    r = w * 0.27
    leg = max(0.0, min(h * 0.22, h - r - h * 0.28))
    cx = x + w / 2
    segments = [
        MoveTo((x, y)),
        LineTo((x, y + h)),
        LineTo((x + w, y + h)),
        LineTo((x + w, y)),
        LineTo((cx + r, y)),
        LineTo((cx + r, y + leg)),
        *_arc(cx, y + leg, r, 0, 180),
        LineTo((cx - r, y)),
        Close(),
    ]
    return Curve(segments, **_soft(color))


def _half_disc(x: float, y: float, w: float, color: str) -> Curve:
    segments = [
        MoveTo((x, y)),
        LineTo((x + w, y)),
        *_arc(x + w / 2, y, w / 2, 0, 180),
        Close(),
    ]
    return Curve(segments, **_soft(color))


def _round_top(x: float, y: float, w: float, h: float, color: str) -> Curve:
    # A tower whose top is a half disc as wide as the tower.
    shoulder = y + h - w / 2
    segments = [
        MoveTo((x, y)),
        LineTo((x + w, y)),
        LineTo((x + w, shoulder)),
        *_arc(x + w / 2, shoulder, w / 2, 0, 180),
        Close(),
    ]
    return Curve(segments, **_soft(color))


def _roof(x: float, y: float, w: float, h: float, color: str) -> Polygon:
    return Polygon([(x, y), (x + w, y), (x + w / 2, y + h)], **_soft(color))


def _ramp(x: float, y: float, w: float, h: float, color: str, rising: bool) -> Polygon:
    peak = (x + w, y + h) if rising else (x, y + h)
    return Polygon([(x, y), (x + w, y), peak], **_soft(color))


def _steps(x: float, y: float, w: float, h: float, color: str, rising: bool) -> Polygon:
    points = [
        (x, y),
        (x + w, y),
        (x + w, y + h),
        (x + w / 2, y + h),
        (x + w / 2, y + h / 2),
        (x, y + h / 2),
    ]
    if not rising:
        points = [(2 * x + w - px, py) for px, py in points]
    return Polygon(points, **_soft(color))


def _disc(x: float, y: float, d: float, color: str) -> Circle:
    return Circle(d / 2, pos=(x + d / 2, y + d / 2), fill_color=color)


def _piece(
    kind: str, x: float, y: float, w: float, h: float, color: str, rising: bool
) -> list[Drawable]:
    """Return the shapes of one piece whose box has its bottom-left corner at
    ``(x, y)`` and measures ``w`` by ``h``.
    """
    match kind:
        case "block" | "column":
            return [_block(x, y, w, h, color)]
        case "arch":
            return [_arch(x, y, w, h, color)]
        case "pillars":
            side = w * 0.3
            return [
                _block(x, y, side, h, color),
                _block(x + w - side, y, side, h, color),
            ]
        case "roof":
            return [_roof(x, y, w, h, color)]
        case "half_disc":
            return [_half_disc(x, y, w, color)]
        case "round_top":
            return [_round_top(x, y, w, h, color)]
        case "disc":
            return [_disc(x, y, w, color)]
        case "ramp":
            return [_ramp(x, y, w, h, color, rising)]
        case "steps":
            return [_steps(x, y, w, h, color, rising)]


def _as_list(value: str | list[str] | None) -> list[str]:
    # A cover property: absent, one line, or a list of lines.
    if value is None:
        return []
    return [value] if isinstance(value, str) else list(value)


def _pick_color(rng: np.random.Generator, avoid: str | None) -> str:
    return str(rng.choice([c for c in _PAINTS if c != avoid]))


def _stack(
    rng: np.random.Generator,
    center_x: float,
    ground_y: float,
    base_width: float,
    levels: int,
    max_height: float,
    narrowing: tuple[float, float] = (0.55, 0.92),
) -> list[Drawable]:
    """Return a stack of ``levels`` pieces standing on ``ground_y``, centred on
    ``center_x``, scaled down about its base when taller than ``max_height``.

    Each level sits on the top of the one under it, its width a fraction of
    that one's drawn from ``narrowing``; the last level is a top piece (a roof,
    a ball, a tower, ...). A one-level stack is a single top piece.
    """
    plan = []  # (kind, center x offset, bottom y offset, width, height, color)
    width, offset_x, offset_y, color = base_width, 0.0, 0.0, None
    kind = None
    for level in range(levels):
        if kind == "pillars":
            kind, low_high = "block", (0.18, 0.26)  # the lintel over the pillars
            width *= rng.uniform(1.0, 1.12)
        else:
            kinds = (
                _TOP_KINDS
                if level == levels - 1
                else (_BASE_KINDS if level == 0 else _MIDDLE_KINDS)
            )
            kind = str(rng.choice([k for k in kinds if level > 0 or k != "column"]))
            low_high = kinds[kind]
            if level > 0:
                narrower = width * rng.uniform(*narrowing)
                offset_x += rng.uniform(-0.8, 0.8) * (width - narrower) / 2
                width = narrower
        piece_width = width * 0.45 if kind == "column" else width
        height = piece_width * rng.uniform(*low_high)
        color = _pick_color(rng, color)
        plan.append((kind, offset_x, offset_y, piece_width, height, color))
        offset_y += height
    scale = min(1.0, max_height / offset_y)
    shapes = []
    for kind, dx, dy, w, h, color in plan:
        w, h, dx, dy = w * scale, h * scale, dx * scale, dy * scale
        rising = bool(rng.integers(2))
        shapes += _piece(
            kind, center_x + dx - w / 2, ground_y + dy, w, h, color, rising
        )
    return shapes


def _bullet_half_disc(size: float, color: str) -> Drawable:
    return _half_disc(-size / 2, -size / 4, size, "blocks.paint_2")


def _bullet_block(size: float, color: str) -> Drawable:
    size *= 0.85
    return Rectangle(
        size, size, corner_radius=_CORNER_RADIUS / 2, fill_color="blocks.paint_1"
    )


def _bullet_roof(size: float, color: str) -> Drawable:
    return _roof(-size / 2, -size * 0.43, size, size * 0.86, "blocks.paint_3")


class PresentationTemplate(PresentationTemplateBase):
    title_right_inset = 2.2  # room the corner and tower blocks take beside the titles
    tower_room = 3.6  # width the tower takes from the right of the content region
    fonts = ["Bowlby One SC", "Nunito"]
    directive_properties = {
        "section": "open a section slide and set the running section, printed "
        "above every later title",
        "blocks": "the decoration of the content slides that follow: "
        "'corner' (default), 'tower' or 'none'",
    }

    commands = {
        "blocks": "the decoration of this slide: corner, tower or none",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#26211c",
                "darkest_gray": "#332c25",
                "darker_gray": "#453d34",
                "dark_gray": "#6b6155",
                "gray": "#aa9f8d",
                "lighter_gray": "#d9ccb4",
                "lightest_gray": "#e7dcc6",
                "white": "#faf5ea",
                "red": "#c4513b",
                "orange": "#e2742e",
                "yellow": "#c99a2e",
                "green": "#5e8a4a",
                "aqua": "#1f7a74",
                "blue": "#3d6a99",
                "purple": "#7a5bb0",
                "blocks.paper": "#f1e7d3",
                "blocks.paint_1": "#1f7a74",
                "blocks.paint_2": "#ec7a33",
                "blocks.paint_3": "#a690d6",
                "blocks.wood": "#d8b47e",
            }
        )

        display, body = "Bowlby One SC", "Nunito"
        config.set_multiple(
            {
                "blocks.seed": 0,
                "region.content.arrange_gap": 0.32,
                "text.font": body,
                "text.fontsize": 12.0,
                "text.line_gap": 0.18,
                "title.font": display,
                "title.fontweight": "regular",
                "title.fontsize": 20.0,
                "subtitle.font": body,
                "subtitle.fontsize": 12.0,
                "subtitle.color": "blocks.paint_1",
                "h3.font": display,
                "h3.fontweight": "regular",
                "h3.fontsize": 12.0,
                "h4.font": display,
                "h4.fontweight": "regular",
                "h4.fontsize": 11.0,
                "h5.font": body,
                "h5.fontsize": 11.0,
                "h6.font": body,
                "h6.fontsize": 10.0,
                "cover.title.font": display,
                "cover.title.fontweight": "regular",
                "cover.title.fontsize": 34.0,
                "cover.subtitle.font": body,
                "cover.subtitle.fontsize": 14.0,
                "cover.subtitle.color": "blocks.paint_1",
                "cover.author.font": body,
                "cover.author.fontweight": "bold",
                "cover.author.fontsize": 10.0,
                "cover.author.color": "dark_gray",
                "cover.logos.anchor": "top-right",
                "table.fontsize": 11.0,
                "table.header_fontweight": "bold",
                "table.header_color": "white",
                "table.header_bg_color": "blocks.paint_1",
                "table.rules": "rows",
                "table.rule_color": "lighter_gray",
                "table.outer_rule_width": 0.02,
                "table.inner_rule_width": 0.02,
                "table.stripe_color": "lightest_gray",
                "table.corner_radius": 0.12,
                "table.padding_x": 0.35,
                "table.padding_y": 0.16,
                "list.bullet.symbols": ["half_disc", "block", "roof"],
                "list.bullet.scale": 0.85,
                "footer.font": display,
                "footer.fontsize": 9.0,
                "footer.color": "black",
            }
        )
        self.bullet_symbols["half_disc"] = _bullet_half_disc
        self.bullet_symbols["block"] = _bullet_block
        self.bullet_symbols["roof"] = _bullet_roof

        self._section: str | None = None
        self._section_count = 0
        self._arrangement = "corner"
        self._slide_arrangement = "corner"
        self._slide_kind = "content"
        # Each ``markdown items`` fence of the open slide: the spacer holding
        # its room in the region it splits, the gap the spacer holds above the
        # row, and the column regions.
        self._item_rows: list[tuple[VSpace, float, list[Region]]] = []

    def setup_layout(self) -> None:
        title = self.layout.get("title")
        title.adjust_borders(top=-0.35, bottom=0.1, right=-self.title_right_inset)
        title.set_arrange_gap(0.15).set_anchor_default("bottom-left")
        content = self.layout.get("content")
        content.adjust_borders(top=-0.6, bottom=-0.2)
        self._content_right = content.right.x

    # --- Slide kinds --------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Set the decoration of the content slides, open a section slide, then
        run the base directive handling.
        """
        arrangement = directive.get("blocks")
        if arrangement is not None:
            self._check_arrangement(arrangement, f"'blocks: {arrangement}'")
            self._arrangement = arrangement
        section = directive.get("section")
        if section is not None:
            self._add_section_slide(str(section))
        super().on_directive(directive)

    def on_slide_start(self) -> None:
        self._slide_kind = "cover" if self.current_slide.is_cover else "content"
        self._item_rows = []
        self._set_slide_arrangement(self._arrangement)

    def blocks(self, arrangement: str) -> None:
        """Set the decoration of the current slide: ``"corner"``, ``"tower"``
        or ``"none"``.

        The first line of the slide: a ``"tower"`` narrows the content region,
        and a text takes its wrap width when it is added. The ``blocks``
        directive property sets the decoration of every later slide.
        """
        self._check_arrangement(arrangement, f"'> blocks : {arrangement!r}'")
        self.check_first_line("blocks")
        self._set_slide_arrangement(arrangement)

    @staticmethod
    def _check_arrangement(arrangement: str, written: str) -> None:
        if arrangement not in _ARRANGEMENTS:
            raise ValueError(
                f"{written} is not a block arrangement; use one of "
                f"{', '.join(_ARRANGEMENTS)}"
            )

    def _set_slide_arrangement(self, arrangement: str) -> None:
        """Make ``arrangement`` the current slide's decoration and give the
        content region the width it leaves.
        """
        self._slide_arrangement = arrangement
        content = self.layout.get("content")
        right = self._content_right - (
            self.tower_room if arrangement == "tower" else 0.0
        )
        content.adjust_borders(right=right - content.right.x)

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return the paper and the blocks of the current slide."""
        W, H = config.slide_width, config.slide_height
        group = Group(anchor="top-left")
        group.add(Rectangle(W, H, fill_color="blocks.paper"))
        if self._slide_kind == "section":
            shapes = self._section_construction()
        elif self._slide_kind == "cover":
            shapes = self._skyline()
        elif self._slide_arrangement == "corner":
            shapes = self._corner_blocks()
        elif self._slide_arrangement == "tower":
            shapes = self._tower()
        else:
            shapes = []
        for shape in shapes:
            group.add(shape)
        return group

    def _rng(self, kind: int) -> np.random.Generator:
        """Return the generator of the current slide's blocks of one ``kind``."""
        return np.random.default_rng(
            (config.get("blocks.seed"), len(self.slides), kind)
        )

    def _skyline(self) -> list[Drawable]:
        """Return a row of stacks along the bottom edge: low under the cover
        text, rising over the right third of the slide.
        """
        W, H = config.slide_width, config.slide_height
        rng = self._rng(0)
        shapes = []
        x = -W / 2 - rng.uniform(0.2, 0.6)
        while x < W / 2 + 0.2:
            width = rng.uniform(1.2, 2.3)
            reach = min(
                1.0, max(0.0, (x + width / 2 + W / 2 - W * _COVER_TEXT_SHARE) / 2.5)
            )
            levels = (
                int(rng.choice([2, 3, 3, 4]))
                if reach > 0.3
                else int(rng.choice([1, 2, 2]))
            )
            max_height = _COVER_SKYLINE_LOW + 3.6 * reach
            shapes += _stack(
                rng,
                x + width / 2,
                -H / 2,
                width,
                levels,
                max_height * rng.uniform(0.8, 1.0),
            )
            x += width + rng.uniform(0.05, 0.4)
        ball = rng.uniform(0.9, 1.3)
        shapes.append(
            _disc(
                W / 2 - rng.uniform(2.6, 4.2),
                H / 2 - 1.0 - ball,
                ball,
                _pick_color(rng, None),
            )
        )
        return shapes

    def _section_construction(self) -> list[Drawable]:
        """Return one large construction on the section slide's block side."""
        W, H = config.slide_width, config.slide_height
        rng = self._rng(1)
        side = 1 if self._section_count % 2 else -1
        center_x = side * (W / 2 - 3.6)
        main_width = rng.uniform(3.0, 3.6)
        shapes = []
        sun = rng.uniform(1.0, 1.4)
        sun_x = center_x + side * (main_width / 2 + rng.uniform(0.1, 0.6)) - sun / 2
        shapes.append(_disc(sun_x, rng.uniform(1.6, 2.6), sun, _pick_color(rng, None)))
        shapes += _stack(
            rng,
            center_x,
            -H / 2,
            main_width,
            int(rng.integers(4, 6)),
            H - 2.2,
            narrowing=(0.7, 0.95),
        )
        side_width = rng.uniform(1.2, 1.7)
        side_x = center_x + side * (
            main_width / 2 + side_width / 2 + rng.uniform(0.05, 0.3)
        )
        shapes += _stack(
            rng, side_x, -H / 2, side_width, int(rng.integers(1, 3)), H * 0.4
        )
        return shapes

    def _corner_blocks(self) -> list[Drawable]:
        """Return a small stack in the top-right corner, a row of low pieces on
        the bottom edge at the left, or both.
        """
        W, H = config.slide_width, config.slide_height
        rng = self._rng(2)
        layout = rng.choice(["top", "bottom", "both", "both"])
        shapes = []
        if layout in ("top", "both"):
            shapes += _stack(
                rng,
                W / 2 - 1.45,
                H / 2 - 1.75,
                rng.uniform(0.9, 1.25),
                int(rng.integers(1, 3)),
                1.3,
            )
        if layout in ("bottom", "both"):
            shapes += self._ground_row(rng, -W / 2 + 0.7, int(rng.integers(2, 4)))
        return shapes

    @staticmethod
    def _ground_row(
        rng: np.random.Generator, left_x: float, count: int
    ) -> list[Drawable]:
        """Return ``count`` low pieces side by side on the bottom edge, at most
        0.52 cm tall: the room under the content region.
        """
        H = config.slide_height
        shapes, x, color = [], left_x, None
        for _ in range(count):
            kind = str(rng.choice(_GROUND_ROW_KINDS))
            height = rng.uniform(0.35, 0.52)
            width = {
                "half_disc": 2 * height,
                "disc": height,
                "round_top": height * 0.75,
            }.get(kind, height * rng.uniform(1.1, 1.8))
            color = _pick_color(rng, color)
            shapes += _piece(
                kind, x, -H / 2, width, height, color, bool(rng.integers(2))
            )
            x += width + rng.uniform(0.04, 0.12)
        return shapes

    def _tower(self) -> list[Drawable]:
        """Return a tall stack standing on the bottom edge beside the page
        number, below the title band.
        """
        W, H = config.slide_width, config.slide_height
        rng = self._rng(3)
        return _stack(
            rng,
            W / 2 - 2.3,
            -H / 2,
            rng.uniform(1.4, 1.75),
            int(rng.integers(5, 7)),
            H - 2.6,
            narrowing=(0.8, 1.0),
        )

    # --- Cover and section --------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the title, one line per subtitle, the authors on one
        line and the dates on the next, stacked from the top-left corner above
        the skyline and set smaller when they do not fit above it.
        """
        W, H = config.slide_width, config.slide_height
        left_x = -W / 2 + 1.1
        stack = [
            Text(
                title,
                font=config.get("cover.title.font"),
                fontsize=config.get("cover.title.fontsize"),
                weight=config.get("cover.title.fontweight"),
                fill_color=config.get("cover.title.color"),
                max_width=W * _COVER_TEXT_SHARE - 1.1,
                line_gap=0.3,
            )
        ]
        for subtitle in _as_list(props.get("subtitle")):
            stack.append(
                Text(
                    subtitle,
                    font=config.get("cover.subtitle.font"),
                    fontsize=config.get("cover.subtitle.fontsize"),
                    weight=config.get("cover.subtitle.fontweight"),
                    fill_color=config.get("cover.subtitle.color"),
                    max_width=W * _COVER_TEXT_SHARE - 1.6,
                )
            )
        for key, weight in (
            ("author", config.get("cover.author.fontweight")),
            ("date", "regular"),
        ):
            line = ", ".join(_as_list(props.get(key)))
            if line:
                stack.append(
                    Text(
                        line,
                        font=config.get("cover.author.font"),
                        fontsize=config.get("cover.author.fontsize"),
                        weight=weight,
                        fill_color=config.get("cover.author.color"),
                        max_width=W * _COVER_TEXT_SHARE - 1.1,
                    )
                )
        gap = 0.45
        top_y = H / 2 - 1.2
        floor_y = -H / 2 + _COVER_SKYLINE_LOW + 0.4
        self.fit_text_height(stack, top_y - floor_y - gap * (len(stack) - 1))
        arrange(stack, pos=(left_x, top_y), anchor="top-left", gap=gap)

        elements = list(stack)
        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices((left_x, H / 2 - 0.7), (W / 2 - 0.7, 0))
            elements += self.cover_logos(logos, frame)
        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    def _add_section_slide(self, name: str) -> None:
        """Build a section slide: the section number and name beside one large
        construction, on alternating sides.
        """
        W, H = config.slide_width, config.slide_height
        self._section = name
        self._section_count += 1
        self.new_slide(is_cover=True)
        self._slide_kind = "section"

        blocks_right = self._section_count % 2
        left_x = -W / 2 + 1.1 if blocks_right else 0.3
        stack = [
            Text(
                f"{self._section_count:02d}",
                font=config.get("title.font"),
                fontsize=44,
                weight=config.get("title.fontweight"),
                fill_color="blocks.paint_2",
            ),
            Text(
                name,
                font=config.get("title.font"),
                fontsize=30,
                weight=config.get("title.fontweight"),
                fill_color=config.get("title.color"),
                max_width=W / 2 - 1.4,
                line_gap=0.3,
            ),
        ]
        gap = 0.4
        self.fit_text_height(stack, H - 2.0 - gap)
        arrange(stack, pos=(left_x, 0.4), anchor="center-left", gap=gap)
        self.current_slide.add(Group(children=stack))
        self.end_slide()

    # --- Title and footer ---------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title, under the running section eyebrow."""
        slide = self.current_slide
        title_region = self.layout.get("title")

        members = Group()

        if self._section:
            eyebrow = Text(
                self._section,
                case="upper",
                font=config.get("text.font"),
                fontsize=7.5,
                weight="bold",
                fill_color="blocks.paint_1",
                letter_spacing=0.18,
                max_width=title_region.width,
            )
            title_region.add(eyebrow)
            members.add(eyebrow)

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
                line_gap=0.12,
            )
            title_region.add(title)
            members.add(title)
            slide.title_text = title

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

    def add_footer(self, show_total: bool = False) -> Group:
        """Build the current slide's footer: the page number on a wooden block
        standing on the bottom edge at the right.
        """
        W, H = config.slide_width, config.slide_height
        number = self.current_slide.number
        if show_total and self.total_slides is None:
            raise ValueError(
                "add_footer(show_total=True) needs a declared total in the presentation"
            )
        label = f"{number}/{self.total_slides}" if show_total else str(number)
        side = 0.62
        width = max(side, 0.2 + 0.2 * len(label))
        right_x = W / 2 - 0.7
        block = _block(right_x - width, -H / 2, width, side, "blocks.wood")
        num_el = Text(
            label,
            font=config.get("footer.font"),
            fontsize=config.get("footer.fontsize"),
            weight=config.get("footer.fontweight"),
            fill_color=config.get("footer.color"),
            pos=(right_x - width / 2, -H / 2 + side / 2),
            anchor="center",
        )
        return Group(children=[block, num_el])

    # --- Items --------------------------------------------------------------
    def add_items(self, blocks: list[Block], args: str) -> None:
        """Render a ``markdown items`` body as two to four columns side by side.

        Each ``###`` heading opens a column: a block on top, the heading under
        it, and the blocks up to the next heading below. The row takes its
        place in the stack of the region it splits (``region=``, the active one
        by default), after what comes before the fence and before what comes
        after it.
        """
        props = eval_props(args)
        region = props.pop("region", "active")
        if props:
            raise ValueError(
                f"unknown 'markdown items' option(s) {', '.join(map(repr, props))}; "
                "valid: 'region'"
            )
        columns: list[tuple[Heading, list[Block]]] = []
        for block in blocks:
            if isinstance(block, Heading) and block.level == 3:
                columns.append((block, []))
            elif not columns:
                raise ValueError(
                    "a 'markdown items' body opens with a '###' heading: each "
                    "'###' heading starts a column"
                )
            else:
                columns[-1][1].append(block)
        if not 2 <= len(columns) <= 4:
            raise ValueError(
                f"a 'markdown items' body holds 2 to 4 columns ('###' headings), "
                f"got {len(columns)}"
            )

        parent = self.resolve_region(region)
        gap_above = parent.arrange_gap if parent.elements else 0.0
        row = len(self._item_rows) + 1
        labels = [f"items_{row}_{index + 1}" for index in range(len(columns))]
        cells = parent.grid([labels], hgap=0.8)
        for label, cell in cells.items():
            cell.set_anchor("top-left")
            self.layout.add(label, cell)
        rng = self._rng(4 + row)
        kinds = rng.permutation(_GLYPH_KINDS)
        first_color = int(rng.integers(len(_PAINTS)))
        for index, (label, (heading, body)) in enumerate(zip(labels, columns)):
            color = _PAINTS[(first_color + index) % len(_PAINTS)]
            self.add_element(self._item_glyph(str(kinds[index]), color), region=label)
            self.add_vspace(0.3, region=label)
            self.add_text(
                inlines_to_markdown(heading.inlines),
                region=label,
                font=config.get("h3.font"),
                fontsize=config.get("h3.fontsize"),
                weight=config.get("h3.fontweight"),
                fill_color=config.get("h3.color"),
            )
            self.add_fragment(body, f"region={label!r}")

        column_regions = [cells[label] for label in labels]
        measure_all(el for cell in column_regions for el in cell.elements)
        for cell in column_regions:
            cell.arrange()
        height = max(union_bbox(cell.elements)[3] for cell in column_regions)
        spacer = VSpace(gap_above + height + parent.arrange_gap)
        parent.add(spacer)
        self._item_rows.append((spacer, gap_above, column_regions))

    def on_slide_arranged(self) -> None:
        """Move each ``markdown items`` row down to the room its spacer holds."""
        for spacer, gap_above, column_regions in self._item_rows:
            _, y, _, h = spacer.get_bbox()
            for cell in column_regions:
                drop = y + h / 2 - gap_above - cell.top.y
                for el in cell.elements:
                    el.shift((0, drop))

    @staticmethod
    def _item_glyph(kind: str, color: str) -> Group:
        """Return one piece standing on the bottom of a 0.95 cm box: every
        glyph of a row takes the same height.
        """
        box_height = 0.95
        width = {"round_top": 0.75, "column": 0.5, "disc": box_height}.get(kind, 1.4)
        height = min(box_height, width * np.mean(_TOP_KINDS.get(kind, (0.75, 0.75))))
        if kind == "half_disc":
            height = width / 2
        shapes = _piece(kind, 0.0, -box_height, width, height, color, True)
        frame = Rectangle(
            1.4,
            box_height,
            pos=(0.0, -box_height),
            anchor="bottom-left",
            fill_opacity=0,
        )
        return Group(children=[frame, *shapes])
