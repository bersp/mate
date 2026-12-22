"""Pebble template: Pale green page with soft, rounded shapes.

A pale sage page with smooth organic blobs in moss, clay, sand and sage
entering from the corners, some overlapping with transparency. Titles are set
in a thin, wide geometric face in capitals, the cover and section slides flush
right; body text is small and light.
Directives: ``section:`` opens an uncounted section slide with the next large
numeral, the title and the directive's ``subtitle:``; ``blobs:`` sets the blob
arrangement of the content slides that follow (``auto``, the default, cycles
``corner``, ``drift`` and ``edge``; ``none`` draws no blobs).
Commands: ``> blobs`` gives one slide its blob arrangement.
Fences: ``markdown contents`` (a row of numbers in thin outlined circles, a
stem down to each label and its description) and ``markdown figures`` (large
figures stacked, each with a caption, on a backdrop of its own); each takes a
bullet list whose items open with their lead in bold.
Colours: full palette + ``pebble.*`` (page, moss, clay, clay_deep, sand, sage,
lichen).
Config: tables are hairline-ruled in ``pebble.clay_deep`` under a moss header.
Fonts: Josefin Sans (Thin and Light) for display type, Mulish (Light) for the
rest.
Footer: the page number with two digits, tracked, bottom right.
Defines: ``background``, ``on_slide_start``, ``add_cover``, ``add_title``,
``add_footer``.
"""

from __future__ import annotations

import functools

import numpy as np

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.authoring import eval_props
from ..core.directive import Directive
from ..core.drawable import Drawable
from ..core.element import measure_all
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.shapes import Circle, Close, CubicTo, Curve, Line, MoveTo, Rectangle
from ..elements.spacing import VSpace
from ..elements.text import Text
from ..parser import BulletList, Paragraph, inlines_to_markdown
from ..parser.ir import Bold

# One blob: centre x, centre y, half-width, half-height (cm), rotation
# (degrees), shape seed, palette colour, fill opacity.
_BlobSpec = tuple[float, float, float, float, float, int, str, float]

_COVER_BLOBS: list[_BlobSpec] = [
    (-5.9, 1.6, 4.4, 3.7, 18, 4, "pebble.moss", 0.94),
    (-4.7, -4.0, 4.3, 2.4, -8, 11, "pebble.clay", 0.78),
    (8.1, 4.5, 2.3, 1.7, -25, 6, "pebble.sage", 0.9),
    (8.3, -4.7, 1.4, 1.2, 30, 8, "pebble.sand", 0.95),
]

_SECTION_BLOBS: list[list[_BlobSpec]] = [
    [
        (-5.2, 1.1, 4.6, 3.9, -14, 21, "pebble.moss", 0.94),
        (-3.0, -4.4, 3.9, 2.4, 6, 22, "pebble.clay", 0.76),
        (8.0, 4.6, 2.3, 1.7, 15, 23, "pebble.lichen", 1.0),
    ],
    [
        (-5.6, -0.9, 4.8, 4.1, 24, 31, "pebble.sage", 0.95),
        (-6.5, 3.8, 3.1, 2.1, -10, 32, "pebble.moss", 0.86),
        (8.0, -4.5, 2.4, 1.6, -20, 33, "pebble.clay", 0.85),
    ],
]

# The arrangements a content slide can carry, keyed by the ``blobs:`` value.
_CONTENT_BLOBS: dict[str, list[_BlobSpec]] = {
    "corner": [
        (7.7, 4.5, 1.9, 1.3, -20, 41, "pebble.sand", 1.0),
        (-7.4, -4.6, 2.3, 1.1, 12, 42, "pebble.moss", 0.88),
    ],
    "drift": [
        (8.95, 2.5, 1.9, 1.1, 62, 51, "pebble.clay", 0.8),
        (9.0, 0.7, 1.6, 0.95, -55, 52, "pebble.moss", 0.82),
        (-8.0, -3.6, 1.4, 1.9, 20, 53, "pebble.sage", 0.95),
    ],
    "edge": [
        (2.4, -5.0, 3.2, 0.95, 4, 61, "pebble.sand", 0.95),
        (5.4, -4.9, 1.9, 0.85, -10, 62, "pebble.clay", 0.72),
        (8.1, 4.7, 1.2, 0.9, 25, 63, "pebble.sage", 0.9),
    ],
    "none": [],
}

# The backdrop of a ``markdown figures`` slide: patches at two corners and a
# small pebble floating on either side of the stack.
_FIGURES_BLOBS: list[_BlobSpec] = [
    (-7.6, -3.0, 1.5, 2.2, 15, 73, "pebble.clay", 0.85),
    (-7.3, -4.8, 1.9, 1.0, -10, 74, "pebble.sage", 0.8),
    (8.0, 3.4, 1.4, 2.0, -20, 75, "pebble.sand", 1.0),
    (8.3, 2.2, 0.9, 1.6, 10, 76, "pebble.moss", 0.82),
    (-5.9, 1.6, 0.32, 0.5, 30, 71, "pebble.clay", 0.7),
    (6.0, -0.9, 0.3, 0.42, -15, 72, "pebble.sand", 1.0),
]

# The arrangements ``blobs: auto`` cycles through, slide by slide.
_CONTENT_CYCLE = ("corner", "drift", "edge")


def _blob_points(spec: _BlobSpec, n_points: int = 12) -> np.ndarray:
    # Points on a closed radial curve: an ellipse wobbled by low harmonics and
    # pushed out into one lobe and in at one dent, deterministic in the spec's
    # seed.
    cx, cy, half_w, half_h, angle, seed, _, _ = spec
    rng = np.random.default_rng(seed)
    thetas = np.linspace(0.0, 2 * np.pi, n_points, endpoint=False)
    thetas += rng.uniform(-0.1, 0.1, n_points)
    radius = np.ones(n_points)
    for harmonic, low, high in ((2, 0.06, 0.16), (3, 0.03, 0.1)):
        phase = rng.uniform(0.0, 2 * np.pi)
        radius += rng.uniform(low, high) * np.cos(harmonic * thetas + phase)
    lobe_angle = rng.uniform(0.0, 2 * np.pi)
    lobe_distance = np.angle(np.exp(1j * (thetas - lobe_angle)))
    radius += rng.uniform(0.12, 0.24) * np.exp(-((lobe_distance / 0.6) ** 2))
    dent_distance = np.angle(np.exp(1j * (thetas - lobe_angle - rng.uniform(1.8, 2.6))))
    radius -= rng.uniform(0.06, 0.14) * np.exp(-((dent_distance / 0.5) ** 2))
    radius /= radius.max() * 0.5 + 0.5
    xs = half_w * radius * np.cos(thetas)
    ys = half_h * radius * np.sin(thetas)
    turn = np.deg2rad(angle)
    cos_t, sin_t = np.cos(turn), np.sin(turn)
    return np.column_stack([cx + xs * cos_t - ys * sin_t, cy + xs * sin_t + ys * cos_t])


def _closed_spline(points: np.ndarray) -> list:
    # Closed Catmull-Rom spline through points: a MoveTo, one CubicTo per
    # span, and a Close.
    n = len(points)
    segments = [MoveTo(tuple(points[0]))]
    for i in range(n):
        p0, p1 = points[i - 1], points[i]
        p2, p3 = points[(i + 1) % n], points[(i + 2) % n]
        segments.append(
            CubicTo(tuple(p1 + (p2 - p0) / 6), tuple(p2 - (p3 - p1) / 6), tuple(p2))
        )
    segments.append(Close())
    return segments


def _blob(spec: _BlobSpec) -> list[Curve]:
    """Return a blob: its body and two smaller pools of the same colour inside
    it, which give the fill an uneven, painted density.
    """
    cx, cy, half_w, half_h, angle, seed, color, opacity = spec
    pieces = [
        Curve(
            _closed_spline(_blob_points(spec)),
            fill_color=color,
            fill_opacity=opacity,
        )
    ]
    rng = np.random.default_rng(seed + 1000)
    for pool_index in range(2):
        scale = rng.uniform(0.45, 0.7)
        offset_x = rng.uniform(-0.25, 0.25) * half_w
        offset_y = rng.uniform(-0.25, 0.25) * half_h
        pool = (
            cx + offset_x,
            cy + offset_y,
            half_w * scale,
            half_h * scale,
            angle + rng.uniform(-30, 30),
            seed + 100 + pool_index,
            color,
            0.2,
        )
        pieces.append(
            Curve(
                _closed_spline(_blob_points(pool)),
                fill_color=color,
                fill_opacity=pool[7],
            )
        )
    return pieces


def _lines(value: str | list[str]) -> list[str]:
    # A directive value read as one line per item.
    return [value] if isinstance(value, str) else list(value)


def _bullet_pebble(size: float, color: str) -> Drawable:
    return Curve(
        _closed_spline(_blob_points((0.0, 0.0, size / 2, size / 2.6, 25, 7, "", 1))),
        fill_color=color,
    )


class PresentationTemplate(PresentationTemplateBase):
    fonts = ["Josefin Sans", "Mulish"]
    directive_properties = {
        "section": "open a numbered section slide with this title and subtitle",
        "blobs": "the blobs of later slides: auto, corner, drift, edge or none",
    }

    commands = {
        "blobs": "the blobs of this slide: auto, corner, drift, edge or none",
    }
    cover_title_room = 4.2  # height the cover title may take, in cm
    section_title_room = 2.2  # height a section title may take, in cm

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#343b2e",
                "darkest_gray": "#3d4536",
                "darker_gray": "#4a5242",
                "dark_gray": "#646c5a",
                "gray": "#a4ab99",
                "lighter_gray": "#d2d8c8",
                "lightest_gray": "#dde2d4",
                "white": "#f4f6f0",
                "red": "#b5634c",
                "orange": "#c68b6c",
                "yellow": "#c4a462",
                "green": "#6c8758",
                "aqua": "#5b8c83",
                "blue": "#687d96",
                "purple": "#8c7290",
                "pebble.page": "#e7ebe0",
                "pebble.moss": "#66735a",
                "pebble.clay": "#c78d6e",
                "pebble.clay_deep": "#a06d55",
                "pebble.sand": "#d9c7a4",
                "pebble.sage": "#a8b694",
                "pebble.lichen": "#ccd5bc",
            }
        )

        display = "Josefin Sans"
        body = "Mulish"
        config.set_multiple(
            {
                "text.font": body,
                "text.fontweight": 300,
                "text.fontsize": 10.0,
                "text.line_gap": 0.21,
                "region.content.arrange_gap": 0.36,
                "title.font": display,
                "title.fontweight": 300,
                "title.fontsize": 18.0,
                "subtitle.font": body,
                "subtitle.fontweight": 300,
                "subtitle.fontsize": 10.5,
                "subtitle.color": "pebble.clay_deep",
                "h3.font": display,
                "h3.fontweight": 300,
                "h3.fontsize": 13.0,
                "h3.color": "pebble.moss",
                "h4.font": display,
                "h4.fontweight": 300,
                "h4.fontsize": 12.0,
                "h4.color": "pebble.moss",
                "h5.font": body,
                "h5.fontweight": 600,
                "h5.fontsize": 10.0,
                "h6.font": body,
                "h6.fontweight": 600,
                "h6.fontsize": 10.0,
                "cover.title.font": display,
                "cover.title.fontweight": 100,
                "cover.title.fontsize": 34.0,
                "cover.subtitle.font": body,
                "cover.subtitle.fontweight": 300,
                "cover.subtitle.fontsize": 12.0,
                "cover.subtitle.color": "pebble.clay_deep",
                "cover.author.font": display,
                "cover.author.fontweight": 300,
                "cover.author.fontsize": 8.5,
                "cover.author.color": "black",
                "table.fontsize": 9.5,
                "table.header_fontweight": 600,
                "table.header_color": "pebble.moss",
                "table.rules": "horizontal",
                "table.rule_color": "pebble.clay_deep",
                "table.outer_rule_width": 0.025,
                "table.inner_rule_width": 0.01,
                "table.padding_x": 0.35,
                "table.padding_y": 0.16,
                "list.bullet.symbols": ["pebble", "circle_outline", "dash"],
                "list.bullet.outline_width": 0.025,
                "footer.font": display,
                "footer.fontweight": 300,
                "footer.fontsize": 8.0,
                "footer.color": "pebble.clay_deep",
            }
        )
        self.bullet_symbols["pebble"] = _bullet_pebble

        self._deck_blobs = "auto"
        self._slide_backdrop: str | None = None
        self._section_count = 0

    def setup_layout(self) -> None:
        self.layout.get("title").adjust_borders(
            top=-0.45, bottom=-0.35
        ).set_anchor_default("bottom-left")

    # --- Directives ---------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Record the blob arrangement and open a section slide, then run the
        base directive handling.
        """
        blobs = directive.get("blobs")
        if blobs is not None:
            self._deck_blobs = self._checked_blobs(blobs)
        section = directive.get("section")
        if section is not None:
            self._add_section(str(section), directive.get("subtitle"))
        super().on_directive(directive)

    @staticmethod
    def _checked_blobs(name: object) -> str:
        """Return ``name`` when it names a blob arrangement or ``auto``."""
        if name != "auto" and name not in _CONTENT_BLOBS:
            names = ", ".join(["auto", *_CONTENT_BLOBS])
            raise ValueError(
                f"blobs: {name!r} is not an arrangement; use one of {names}"
            )
        return name

    def on_slide_start(self) -> None:
        """Give the slide the deck's blob arrangement."""
        self._slide_backdrop = None

    def blobs(self, name: str) -> None:
        """Give this slide the blob arrangement ``name``: ``auto``, ``corner``,
        ``drift``, ``edge`` or ``none``.
        """
        self._slide_backdrop = self._checked_blobs(name)

    def _add_section(self, title: str, subtitle: str | list[str] | None) -> None:
        """Build a section slide: the section's numeral, its title and the
        subtitle, flush right beside the blobs.
        """
        W = config.slide_width
        self._section_count += 1
        self.new_slide(counted=False)
        index = (self._section_count - 1) % len(_SECTION_BLOBS)
        self._slide_backdrop = f"section-{index}"

        title_text = Text(
            title,
            case="upper",
            font=config.get("cover.title.font"),
            fontsize=30,
            weight=100,
            fill_color="black",
            letter_spacing=0.04,
            max_width=W * 0.42,
            text_align="right",
            line_gap=0.25,
        )
        self.fit_text_height([title_text], self.section_title_room)
        stack = [
            Text(
                f"{self._section_count:02d}",
                font=config.get("cover.title.font"),
                fontsize=78,
                weight=100,
                fill_color="black",
            ),
            title_text,
        ]
        for line in _lines(subtitle) if subtitle is not None else []:
            stack.append(
                Text(
                    str(line),
                    font=config.get("cover.subtitle.font"),
                    fontsize=config.get("cover.subtitle.fontsize"),
                    weight=config.get("cover.subtitle.fontweight"),
                    fill_color=config.get("cover.subtitle.color"),
                    max_width=W * 0.3,
                    text_align="right",
                )
            )
        for el in stack:
            el.set_align("right")
        arrange(stack, pos=(W / 2 - 1.2, 0.4), anchor="center-right", gap=0.5)
        self.current_slide.add(Group(children=stack))
        self.end_slide()

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return the backdrop of the current kind of slide."""
        slide = self.current_slide
        if slide.is_cover:
            return self._backdrop("cover")
        blobs = self._slide_backdrop or self._deck_blobs
        if blobs == "auto":
            blobs = _CONTENT_CYCLE[(slide.number - 1) % len(_CONTENT_CYCLE)]
        return self._backdrop(blobs)

    @functools.cache
    def _backdrop(self, kind: str) -> Group:
        """Return the page and the blobs of one kind of slide."""
        W, H = config.slide_width, config.slide_height
        if kind == "cover":
            specs = _COVER_BLOBS
        elif kind == "figures":
            specs = _FIGURES_BLOBS
        elif kind.startswith("section-"):
            specs = _SECTION_BLOBS[int(kind.removeprefix("section-"))]
        else:
            specs = _CONTENT_BLOBS[kind]
        group = Group(anchor="top-left")
        group.add(Rectangle(W, H, fill_color="pebble.page"))
        for spec in specs:
            for piece in _blob(spec):
                group.add(piece)
        return group

    # --- Cover --------------------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the title in capitals and the subtitle, flush right
        on the open side of the page, and the authors over the date in the
        bottom right corner.

        A list for ``subtitle``, ``author`` or ``date`` sets one line per item.
        The title shrinks to fit ``cover_title_room``.
        """
        W, H = config.slide_width, config.slide_height
        right_x = W / 2 - 1.2

        title_text = Text(
            title,
            case="upper",
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            letter_spacing=0.03,
            max_width=W * 0.5,
            text_align="right",
            line_gap=0.3,
        )
        self.fit_text_height([title_text], self.cover_title_room)
        stack = [title_text]
        subtitle = props.get("subtitle")
        for index, line in enumerate(_lines(subtitle) if subtitle else []):
            if index == 0:
                stack.append(VSpace(0.6))
            stack.append(
                Text(
                    line,
                    font=config.get("cover.subtitle.font"),
                    fontsize=config.get("cover.subtitle.fontsize"),
                    weight=config.get("cover.subtitle.fontweight"),
                    fill_color=config.get("cover.subtitle.color"),
                    max_width=W * 0.34,
                    text_align="right",
                )
            )
        for el in stack:
            el.set_align("right")
        arrange(stack, pos=(right_x, 0.5), anchor="center-right", gap=0.15)

        elements = list(stack)
        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices(
                (-W / 2 + 0.8, H / 2 - 0.8), (W / 2 - 0.8, -H / 2 + 0.8)
            )
            elements += self.cover_logos(logos, frame)
        meta = [
            Text(
                part,
                case="upper",
                font=config.get("cover.author.font"),
                fontsize=config.get("cover.author.fontsize"),
                weight=config.get("cover.author.fontweight"),
                fill_color=config.get("cover.author.color"),
                letter_spacing=0.18,
                align="right",
            )
            for key in ("author", "date")
            if props.get(key)
            for part in _lines(props[key])
        ]
        if meta:
            arrange(meta, pos=(right_x, -H / 2 + 0.9), anchor="bottom-right", gap=0.18)
            elements += meta

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    # --- Content title ------------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title in tracked capitals, and the
        subtitle under it.

        An empty title draws nothing.
        """
        slide = self.current_slide
        title_region = self.layout.get("title")

        members = Group()

        if slide.title:
            title_width = config.get("title.max_width")
            if title_width is None:
                title_width = title_region.width
            title = Text(
                slide.title,
                case="upper",
                font=config.get("title.font"),
                fontsize=config.get("title.fontsize"),
                weight=config.get("title.fontweight"),
                fill_color=config.get("title.color"),
                letter_spacing=0.07,
                max_width=title_width,
                line_gap=0.2,
            )
            title_region.add(title)
            members.add(title)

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

    # --- Footer -------------------------------------------------------------
    def add_footer(self, show_total: bool = False) -> Group:
        """Build the current slide's footer: the page number with two digits,
        tracked, at the footer's right edge.
        """
        footer_region = self.layout.get("footer")
        number = self.current_slide.number

        if show_total and self.total_slides is None:
            raise ValueError(
                "add_footer(show_total=True) needs a declared total in the presentation"
            )
        label = f"{number:02d}"
        if show_total:
            label += f" / {self.total_slides:02d}"

        return Group(
            children=[
                Text(
                    label,
                    font=config.get("footer.font"),
                    fontsize=config.get("footer.fontsize"),
                    weight=config.get("footer.fontweight"),
                    fill_color=config.get("footer.color"),
                    letter_spacing=0.15,
                    pos=footer_region.get_anchor_point("center-right"),
                    anchor="center-right",
                )
            ]
        )

    # --- Contents and figures -----------------------------------------------
    def _bold_led_items(self, blocks: list, fence: str) -> list[tuple[str, str]]:
        """Return the ``(lead, rest)`` pair of every item of the one bullet
        list a ``fence`` body holds: the bold run that opens the item and the
        text after it.
        """
        example = "- **Lead words** the text that follows"
        if len(blocks) != 1 or not isinstance(blocks[0], BulletList):
            raise ValueError(
                f"a 'markdown {fence}' body is one bullet list, one item per entry: "
                f"{example!r}"
            )
        items = []
        for item in blocks[0].items:
            first = item.blocks[0]
            if (
                not isinstance(first, Paragraph)
                or not first.inlines
                or not isinstance(first.inlines[0], Bold)
            ):
                raise ValueError(
                    f"each item of a 'markdown {fence}' list opens with its lead in "
                    f"bold: {example!r}"
                )
            lead = inlines_to_markdown(first.inlines[0].children)
            rest = inlines_to_markdown(first.inlines[1:]).strip()
            items.append((lead, rest))
        return items

    def add_contents(self, blocks: list, args: str) -> Group:
        """Render a ``markdown contents`` body as a row of entries, centred in
        the region: a two-digit number in a thin outlined circle, a stem down
        to the label in capitals, and the description under it.

        The body is one bullet list; each item opens with its label in bold and
        the description follows (``- **Soil** what the cores measure``).
        ``region=`` in ``args`` names the target region.
        """
        props = eval_props(args)
        target_region = self.resolve_region(props.pop("region", "active"))
        items = self._bold_led_items(blocks, "contents")
        if not 1 <= len(items) <= 5:
            raise ValueError(
                f"a 'markdown contents' list holds 1 to 5 items; this one holds "
                f"{len(items)}"
            )

        width = target_region.width - self.content_indent
        column = width / len(items)
        radius = 0.72
        stem = 0.55
        label_font = config.get("title.font")
        labels, descriptions = [], []
        for lead, rest in items:
            labels.append(
                Text(
                    lead,
                    case="upper",
                    font=label_font,
                    fontsize=13,
                    weight=300,
                    fill_color="black",
                    letter_spacing=0.06,
                    max_width=column - 0.4,
                    text_align="center",
                )
            )
            descriptions.append(
                Text(
                    rest,
                    fontsize=config.get("text.fontsize"),
                    fill_color="pebble.clay_deep",
                    max_width=column - 0.6,
                    text_align="center",
                    line_gap=0.12,
                )
                if rest
                else None
            )
        measure_all(labels + [d for d in descriptions if d is not None])

        members = Group(align="center")
        for index, (label, description) in enumerate(zip(labels, descriptions)):
            x = (index + 0.5) * column
            members.add(
                Circle(
                    radius,
                    pos=(x, -radius),
                    fill_opacity=0,
                    stroke_color="pebble.clay_deep",
                    stroke_width=0.025,
                )
            )
            members.add(
                Text(
                    f"{index + 1:02d}",
                    font=label_font,
                    fontsize=22,
                    weight=100,
                    fill_color="black",
                    pos=(x, -radius),
                )
            )
            members.add(
                Line(
                    (x, -2 * radius),
                    (x, -2 * radius - stem),
                    stroke_color="pebble.clay_deep",
                    stroke_width=0.025,
                )
            )
            label.set_anchor("top-center")
            label.move_to((x, -2 * radius - stem - 0.22))
            members.add(label)
            if description is not None:
                description.set_anchor("top-center")
                description.move_to(
                    (x, -2 * radius - stem - 0.22 - label.get_height() - 0.3)
                )
                members.add(description)

        target_region.set_anchor("center")
        self.current_slide.add(members)
        target_region.add(members)
        return members

    def add_figures(self, blocks: list, args: str) -> Group:
        """Render a ``markdown figures`` body as large figures stacked down the
        middle of the region, each with its caption under it.

        The body is one bullet list; each item opens with its figure in bold
        and the caption follows (``- **333,000** earths make the Sun's
        mass``). ``region=`` in ``args`` names the target region; a slide with
        an empty title takes the whole page inside its margins. The slide takes
        the figures backdrop, with a pebble floating on either side.
        """
        props = eval_props(args)
        default_region = "active" if self.current_slide.title else "full_with_margins"
        target_region = self.resolve_region(props.pop("region", default_region))
        items = self._bold_led_items(blocks, "figures")

        width = target_region.width - self.content_indent
        fontsize = 48 if len(items) <= 3 else 34
        stack = []
        for index, (lead, rest) in enumerate(items):
            if index:
                stack.append(VSpace(0.6))
            stack.append(
                Text(
                    lead,
                    font=config.get("title.font"),
                    fontsize=fontsize,
                    weight=100,
                    fill_color="black",
                    max_width=width,
                    text_align="center",
                )
            )
            if rest:
                stack.append(VSpace(0.42))
                stack.append(
                    Text(
                        rest,
                        fill_color="pebble.clay_deep",
                        max_width=width,
                        text_align="center",
                    )
                )
        arrange(stack, pos=(0, 0), anchor="top-center")
        members = Group(children=stack, align="center")

        target_region.set_anchor("center")
        self._slide_backdrop = "figures"
        self.current_slide.add(members)
        target_region.add(members)
        return members
