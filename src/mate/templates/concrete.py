"""Concrete template: Black page with heavy capitals and a few bright colors.

A dark brutalist pitch theme: a charcoal card inset on a light mat, hairlines
dividing it into panels, titles in heavy condensed capitals pushed into a
corner, numbered tiles as flat colour blocks, and small interface marks (a
plus, two squares, a minus, outlined labels) in the corners.
Directives: ``panels`` divides the card of later slides (``full``, ``split``,
``panel`` or ``band``), ``title_corner`` sets their title at the ``top-left``
or the ``bottom-left``, ``accent`` picks the colour of their panel, band, tiles
and table headers (a palette name, or ``cycle`` through
``concrete.tile_colors`` slide by slide), ``section`` labels them with the
running section and, on a cover, makes the cover a section divider, and
``image`` fills the cover's image panel.
Commands: ``> panels`` and ``> accent`` set the same for one slide, from its
first line; ``> waveform`` adds a waveform mark; ``> image panel`` fills a
region with an image.
Fences: ``markdown tiles`` sets a list as a grid of numbered tiles.
Colours: ``concrete.*`` (mat, card, hairline, ink, muted, ink_on_accent,
tile_1, tile_2, tile_3) and the gray ramp, retinted for the dark card.
Config: ``concrete.panels`` and ``concrete.title_corner`` are the
values in force before any directive, ``concrete.tile_colors`` the accents
cycled, and ``concrete.bottom_title_fontsize`` the size of a title in the
bottom corner.
Fonts: Big Shoulders Display, Archivo and Fragment Mono.
Footer: the page number in an outlined label at the top right.
Defines: ``background``, ``on_slide_start``, ``add_cover``, ``add_title``,
``add_footer``, ``add_text``, ``add_bullet_item``, ``add_table``,
``add_tiles``.
"""

from __future__ import annotations

import functools
import math

import numpy as np

from ..composition.layout import Region
from ..config import config
from ..core.authoring import eval_props
from ..core.directive import Directive
from ..core.drawable import Drawable
from ..core.element import Anchor, Element, HAlign, measure_all
from ..core.template import PresentationTemplateBase
from ..core.vec import VecLike
from ..elements.code import mono_metrics
from ..elements.group import Group
from ..elements.image import Image
from ..elements.shapes import Line, Polygon, Rectangle
from ..elements.table import Table
from ..elements.text import Text
from ..parser.ir import Block, BulletList, OrderedList, Paragraph
from ..parser.serialize import inlines_to_markdown

_PT_TO_CM = 2.54 / 72.0
_PANEL_KINDS = ("full", "split", "panel", "band")
_TITLE_CORNERS = ("top-left", "bottom-left")
_HAIRLINE = 0.02


def _check_choice(name: str, value: object, choices: tuple[str, ...]) -> str:
    """Return ``value`` when it is one of ``choices``, else raise naming ``name``."""
    if value not in choices:
        listed = ", ".join(repr(choice) for choice in choices)
        raise ValueError(f"{name}: {value!r} is not one of {listed}")
    return value


def _window_marks(
    right_x: float, center_y: float, color: str, size: float = 0.17
) -> list:
    """Return a plus, a pair of stacked squares and a minus, set right to left
    from ``right_x`` on the line ``center_y``.
    """
    stroke = {"stroke_color": color, "stroke_width": 0.022}
    half = size / 2
    step = size * 1.9
    minus_x = right_x - half
    squares_x = minus_x - step
    plus_x = squares_x - step
    square = size * 0.72
    return [
        Line((minus_x - half, center_y), (minus_x + half, center_y), **stroke),
        Rectangle(
            square,
            square,
            pos=(squares_x - size * 0.12, center_y - size * 0.12),
            fill_opacity=0,
            **stroke,
        ),
        Rectangle(
            square,
            square,
            pos=(squares_x + size * 0.12, center_y + size * 0.12),
            fill_opacity=0,
            **stroke,
        ),
        Line((plus_x - half, center_y), (plus_x + half, center_y), **stroke),
        Line((plus_x, center_y - half), (plus_x, center_y + half), **stroke),
    ]


def _window_marks_width(size: float = 0.17) -> float:
    """Return the width the marks of :func:`_window_marks` take."""
    return size + 2 * size * 1.9


def _as_list(value: str | list[str] | None) -> list[str]:
    """Return a cover property as a list of lines: none, one, or the list."""
    if value is None:
        return []
    return [value] if isinstance(value, str) else list(value)


def _stacked_lines(value: str | list[str]) -> str:
    """Return a cover property as Markdown text, one line per item."""
    return "\\\n".join(_as_list(value))


def _sparkle(center: VecLike, radius: float, color: str) -> Polygon:
    """Return a four-pointed star of outer ``radius`` around ``center``."""
    cx, cy = center
    inner = radius * 0.22
    points = []
    for index in range(8):
        angle = math.pi / 2 + index * math.pi / 4
        reach = radius if index % 2 == 0 else inner
        points.append((cx + reach * math.cos(angle), cy + reach * math.sin(angle)))
    return Polygon(points, fill_color=color)


def _bullet_plus(size: float, color: str) -> Drawable:
    arm = size / 2
    bar = size * 0.14
    return Polygon(
        [
            (-bar, arm),
            (bar, arm),
            (bar, bar),
            (arm, bar),
            (arm, -bar),
            (bar, -bar),
            (bar, -arm),
            (-bar, -arm),
            (-bar, -bar),
            (-arm, -bar),
            (-arm, bar),
            (-bar, bar),
        ],
        fill_color=color,
    )


class Waveform(Polygon):
    """A symmetric burst of spikes about a horizontal axis, like the trace of
    a short sound.

    Parameters
    ----------
    width, height : float
        Extent of the burst in cm. Positional.
    spikes : int, optional
        Number of spikes on each side of the axis.
    seed : int, optional
        Seed of the spike heights; equal seeds draw equal bursts.
    **polygon_kwargs
        Forwarded to :class:`~mate.elements.shapes.Polygon`.
    """

    def __init__(
        self,
        width: float,
        height: float,
        *,
        spikes: int = 26,
        seed: int = 0,
        **polygon_kwargs,
    ) -> None:
        rng = np.random.default_rng(seed)
        xs = np.linspace(-width / 2, width / 2, 2 * spikes + 1)
        reach = xs / (width / 2)
        envelope = 0.18 + 0.82 * np.exp(-((reach / 0.42) ** 2))
        envelope *= 1 - reach**8
        heights = envelope * height / 2
        heights[1::2] *= rng.uniform(0.35, 1.0, spikes)
        heights[0::2] *= 0.1
        top = [(float(x), float(h)) for x, h in zip(xs, heights)]
        bottom = [(x, -h) for x, h in reversed(top)]
        super().__init__(top + bottom, **polygon_kwargs)


class NumberedTiles(Group):
    """A grid of numbered tiles: each one a flat colour block carrying a large
    two-digit number and a short text below it.

    Construction measures every text of the grid in one pass, then
    :meth:`build` places the pieces in a local frame whose origin is the grid's
    top-left corner.

    Parameters
    ----------
    items : list of str
        The Markdown text of each tile, in reading order. Positional.
    width : float
        Width of the whole grid in cm.
    colors : list of str
        Fill of each tile (palette names or hex), cycled over the tiles.
    columns : int, optional
        Tiles per row. ``None`` fits as many 3 cm tiles in ``width`` as the
        items allow.
    start : int, optional
        Number of the first tile.
    bare : bool, optional
        Draw the numbers and texts with no block under them, split by
        hairlines: the form a grid takes on a surface already in colour.
    ink : str, optional
        Colour of the numbers, the texts and the hairlines.
    pos, anchor, align, placement, z_order, id
        Keyword-only. See :class:`~mate.core.element.Element`.
    """

    min_tile_width = 3.0
    padding = 0.24
    corner_radius = 0.06

    def __init__(
        self,
        items: list[str],
        *,
        width: float,
        colors: list[str],
        columns: int | None = None,
        start: int = 1,
        bare: bool = False,
        ink: str = "concrete.ink_on_accent",
        pos: VecLike | None = None,
        anchor: Anchor = "center",
        align: HAlign | None = None,
        z_order: float | None = None,
        id=None,
    ) -> None:
        self.width = width
        self.colors = colors
        self.bare = bare
        self.ink = ink
        self.gap = 0.5 if bare else 0.18
        if columns is None:
            fit = int((width + self.gap) // (self.min_tile_width + self.gap))
            columns = max(1, min(len(items), fit))
        self.columns = columns
        self.tile_width = (width - (columns - 1) * self.gap) / columns
        inset = 0.0 if bare else self.padding
        self.numbers = [
            Text(
                f"{start + index:02d}",
                font=config.get("title.font"),
                fontsize=22.0,
                weight=800,
                fill_color=ink,
                anchor="top-left",
            )
            for index in range(len(items))
        ]
        self.texts = [
            Text(
                item,
                font=config.get("text.font"),
                fontsize=config.get("text.fontsize") * 0.78,
                fill_color=ink,
                max_width=self.tile_width - 2 * inset,
                line_gap=0.11,
                anchor="top-left",
            )
            for item in items
        ]
        measure_all(self.numbers[:1] + self.texts)
        super().__init__(
            self.build(), pos=pos, anchor=anchor, align=align, z_order=z_order, id=id
        )

    def build(self) -> list[Element]:
        """Return the blocks, numbers, texts and hairlines of the grid."""
        inset_x = 0.0 if self.bare else self.padding
        inset_y = 0.06 if self.bare else self.padding
        number_height = self.numbers[0].get_height()
        text_gap = 0.22
        members: list[Element] = []
        row_top = 0.0
        for row_start in range(0, len(self.texts), self.columns):
            row = range(row_start, min(row_start + self.columns, len(self.texts)))
            text_height = max(self.texts[index].get_height() for index in row)
            row_height = 2 * inset_y + number_height + text_gap + text_height + 0.08
            for column, index in enumerate(row):
                left = column * (self.tile_width + self.gap)
                if self.bare:
                    if column > 0:
                        separator_x = left - self.gap / 2
                        members.append(
                            Line(
                                (separator_x, row_top),
                                (separator_x, row_top - row_height),
                                stroke_color=self.ink,
                                stroke_opacity=0.4,
                                stroke_width=_HAIRLINE,
                            )
                        )
                else:
                    members.append(
                        Rectangle(
                            self.tile_width,
                            row_height,
                            corner_radius=self.corner_radius,
                            fill_color=self.colors[index % len(self.colors)],
                            pos=(left, row_top),
                            anchor="top-left",
                        )
                    )
                number = self.numbers[index]
                number.move_to((left + inset_x, row_top - inset_y))
                text = self.texts[index]
                text.move_to(
                    (left + inset_x, row_top - inset_y - number_height - text_gap)
                )
                members += [number, text]
            row_top -= row_height + self.gap
        return members


class PresentationTemplate(PresentationTemplateBase):
    inset = 0.22  # mat visible around the card
    card_radius = 0.3
    padding = 0.55  # card edge to content
    strip_height = 0.78  # interface strip across the top of the card
    split_fraction = 0.63  # share of the card left of a split
    band_height = 2.9
    top_title_height = 1.9
    bottom_title_height = 2.8
    fonts = ["Archivo", "Big Shoulders Display", "Fragment Mono"]
    directive_properties = {
        "panels": "how later slides divide the card: full, split, panel or band",
        "title_corner": "where later titles sit: 'top-left' or 'bottom-left'",
        "accent": "colour of later panels, bands and tiles: a palette name, or 'cycle'",
        "section": "the running section, labelled at the top of later slides; "
        "on a cover, makes it a section divider",
        "image": "an image file for the cover's image panel",
    }

    commands = {
        "panels": "the panels of this slide's card: full, split, panel or band",
        "accent": "the accent of this slide: a palette name, or cycle",
        "waveform": "a waveform mark",
        "image_panel": "an image filling a region, cropped to its proportions",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "darkest_gray": "#2a2927",
                "darker_gray": "#3d3b38",
                "dark_gray": "#8e8a82",
                "gray": "#aaa69e",
                "lighter_gray": "#c9c5bd",
                "lightest_gray": "#e0dcd4",
                "concrete.mat": "#d4d0c7",
                "concrete.card": "#1c1b19",
                "concrete.hairline": "#4a4844",
                "concrete.ink": "#f2efe8",
                "concrete.muted": "#9a968e",
                "concrete.ink_on_accent": "#161513",
                "concrete.tile_1": "#c8f03c",
                "concrete.tile_2": "#ff6a2b",
                "concrete.tile_3": "#ff94c6",
            }
        )

        title_font = "Big Shoulders Display"
        text_font = "Archivo"
        label_font = "Fragment Mono"
        config.set_multiple(
            {
                "text.font": text_font,
                "text.fontsize": 11.0,
                "text.color": "concrete.ink",
                "text.line_gap": 0.16,
                "region.content.arrange_gap": 0.32,
                "title.font": title_font,
                "title.fontweight": 900,
                "title.fontsize": 32.0,
                "title.color": "concrete.ink",
                "subtitle.font": text_font,
                "subtitle.fontsize": 11.0,
                "subtitle.color": "concrete.muted",
                "h3.font": title_font,
                "h3.fontweight": 800,
                "h3.fontsize": 17.0,
                "h3.color": "concrete.ink",
                "h4.font": text_font,
                "h4.fontweight": 600,
                "h4.fontsize": 11.0,
                "h4.color": "concrete.ink",
                "h5.font": text_font,
                "h5.fontweight": 600,
                "h5.fontsize": 10.0,
                "h5.color": "concrete.muted",
                "h6.font": text_font,
                "h6.fontweight": 600,
                "h6.fontsize": 9.0,
                "h6.color": "concrete.muted",
                "cover.title.font": title_font,
                "cover.title.fontweight": 900,
                "cover.title.fontsize": 66.0,
                "cover.title.color": "concrete.ink",
                "cover.subtitle.font": text_font,
                "cover.subtitle.fontsize": 12.0,
                "cover.subtitle.color": "concrete.ink",
                "cover.author.font": label_font,
                "cover.author.fontsize": 6.5,
                "cover.author.color": "concrete.ink",
                "math.fontsize": 12.0,
                "math.color": "concrete.ink",
                "table.font": text_font,
                "table.fontsize": 9.5,
                "table.header_fontweight": 600,
                "table.header_color": "concrete.ink_on_accent",
                "table.rules": "rows",
                "table.rule_color": "concrete.hairline",
                "table.outer_rule_width": _HAIRLINE,
                "table.inner_rule_width": _HAIRLINE,
                "table.padding_y": 0.16,
                "list.bullet.symbols": ["plus", "dash", "square_outline"],
                "list.bullet.scale": 0.8,
                "list.bullet.gap": 0.22,
                "footer.font": label_font,
                "footer.fontsize": 6.5,
                "footer.color": "concrete.ink",
                "concrete.panels": "full",
                "concrete.title_corner": "top-left",
                "concrete.tile_colors": [
                    "concrete.tile_1",
                    "concrete.tile_2",
                    "concrete.tile_3",
                ],
                "concrete.bottom_title_fontsize": 46.0,
            }
        )
        self.bullet_symbols["plus"] = _bullet_plus

        self._section: str | None = None
        self._section_count = 0
        self._accent: str | None = None
        self._slide_accent_color: str | None = None

    def setup_layout(self) -> None:
        self._panels = _check_choice(
            "concrete.panels", config.get("concrete.panels"), _PANEL_KINDS
        )
        self._title_corner = _check_choice(
            "concrete.title_corner",
            config.get("concrete.title_corner"),
            _TITLE_CORNERS,
        )
        self._slide_panels = self._panels
        self._build_panel_regions()

    def on_slide_start(self) -> None:
        """Reset the slide's panels and accent to the values the directives
        set, and give the regions the geometry of those panels.
        """
        self._slide_panels = self._panels
        self._slide_accent_color = self._accent
        self._build_panel_regions()

    # --- Geometry -----------------------------------------------------------
    def _card(self) -> tuple[float, float, float, float]:
        """Return the left, right, top and bottom edges of the card."""
        W, H = config.slide_width, config.slide_height
        return (
            -W / 2 + self.inset,
            W / 2 - self.inset,
            H / 2 - self.inset,
            -H / 2 + self.inset,
        )

    def _split_x(self) -> float:
        left, right, _, _ = self._card()
        return left + (right - left) * self.split_fraction

    def _strip_y(self) -> float:
        """Return the centre line of the interface strip."""
        return self._card()[2] - self.strip_height / 2

    def _band_on_top(self) -> bool:
        return self._slide_panels == "band" and self._title_corner == "bottom-left"

    def _accent_region_names(self) -> tuple[str, ...]:
        """Return the regions that lie on the accent colour."""
        return {"panel": ("side",), "band": ("band",)}.get(self._slide_panels, ())

    def _is_accent_region(self, region: Region) -> bool:
        return any(
            self.layout.regions.get(name) is region
            for name in self._accent_region_names()
        )

    def _build_panel_regions(self) -> None:
        """Replace the ``title`` and ``content`` regions with the ones the
        slide's panels and the title corner give, and add ``side`` or ``band``
        when the panels have one.
        """
        left, right, top, bottom = self._card()
        pad = self.padding
        inner_left, inner_right = left + pad, right - pad
        inner_top, inner_bottom = top - self.strip_height, bottom + pad
        column_right = inner_right
        if self._slide_panels in ("split", "panel"):
            column_right = self._split_x() - pad

        content_top, content_bottom = inner_top, inner_bottom
        if self._title_corner == "top-left":
            title = Region.from_vertices(
                (inner_left, inner_top),
                (column_right, inner_top - self.top_title_height),
                anchor="top-left",
                arrange_gap=0.2,
            )
            content_top = (
                inner_top
                - self.top_title_height
                - (0.55 if self._slide_panels == "full" else 0.3)
            )
        else:
            title = Region.from_vertices(
                (inner_left, inner_bottom + self.bottom_title_height),
                (column_right, inner_bottom),
                anchor="bottom-left",
                arrange_gap=0.2,
            )
            content_bottom = inner_bottom + self.bottom_title_height + 0.4

        for name in ("side", "band"):
            self.layout.regions.pop(name, None)
        gap = config.get("region.content.arrange_gap")
        if self._slide_panels in ("split", "panel"):
            self.layout.add(
                "side",
                Region.from_vertices(
                    (self._split_x() + pad, inner_top),
                    (inner_right, inner_bottom),
                    arrange_gap=gap,
                ),
            )
        if self._slide_panels == "band":
            band_pad = 0.45
            if self._band_on_top():
                band = (
                    (inner_left, inner_top),
                    (inner_right, top - self.band_height + band_pad),
                )
                content_top = top - self.band_height - 0.4
            else:
                band = (
                    (inner_left, bottom + self.band_height - band_pad),
                    (inner_right, bottom + band_pad),
                )
                content_bottom = bottom + self.band_height + 0.4
            self.layout.add("band", Region.from_vertices(*band, arrange_gap=gap))

        self.layout.add("title", title)
        self.layout.add(
            "content",
            Region.from_vertices(
                (inner_left, content_top),
                (column_right, content_bottom),
                anchor=config.get("region.content.anchor"),
                arrange_gap=gap,
            ),
        )
        self.layout.set_default_active("content")

    def _slide_accent(self) -> str:
        """Return the accent colour of the current slide."""
        if self._slide_accent_color is not None:
            return self._slide_accent_color
        colors = config.get("concrete.tile_colors")
        number = self.current_slide.number or self._section_count or 1
        return colors[(number - 1) % len(colors)]

    def _label(
        self,
        label: str,
        *,
        x: float,
        y: float,
        side: str,
        color: str,
        font: str,
        fontsize: float,
    ) -> list[Element]:
        """Return an outlined label: ``label`` in a thin box centred on ``y``,
        its ``side`` edge (``"left"`` or ``"right"``) at ``x``.
        """
        width = len(label) * mono_metrics(font, fontsize, "regular")[0] + 0.28
        height = fontsize * _PT_TO_CM * 1.45
        center_x = x + width / 2 if side == "left" else x - width / 2
        return [
            Rectangle(
                width,
                height,
                pos=(center_x, y),
                fill_opacity=0,
                stroke_color=color,
                stroke_width=_HAIRLINE,
            ),
            Text(
                label,
                font=font,
                fontsize=fontsize,
                weight="regular",
                fill_color=color,
                pos=(center_x, y),
            ),
        ]

    # --- Directives ---------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Record the panels, the title corner, the accent and the running
        section, then run the base directive handling.
        """
        panels = directive.get("panels")
        title_corner = directive.get("title_corner")
        if panels is not None:
            self._panels = _check_choice("panels", panels, _PANEL_KINDS)
        if title_corner is not None:
            self._title_corner = _check_choice(
                "title_corner", title_corner, _TITLE_CORNERS
            )
        accent = directive.get("accent")
        if accent is not None:
            self._accent = self._accent_color(accent)
        section = directive.get("section")
        if section is not None:
            self._section = str(section)
            if directive.get("cover"):
                self._section_count += 1
        super().on_directive(directive)

    @staticmethod
    def _accent_color(accent: str) -> str | None:
        """Return the palette name ``accent`` names, ``None`` for ``"cycle"``;
        raise on a name the palette lacks.
        """
        if accent == "cycle":
            return None
        config.colors.get(accent)
        return accent

    def panels(self, kind: str) -> None:
        """Divide this slide's card into ``kind`` panels: ``"full"``,
        ``"split"``, ``"panel"`` or ``"band"``.

        The first line of the slide: the content regions take the geometry of
        the panels, and the title is built again in the column they leave
        it. Content added before it raises :class:`ValueError`. The
        ``panels`` directive sets the panels of every later slide.
        """
        kind = _check_choice("panels", kind, _PANEL_KINDS)
        self.check_first_line("panels")
        self._slide_panels = kind
        self._build_panel_regions()
        self.rebuild_title()

    def accent(self, color: str) -> None:
        """Set this slide's accent, the colour of its panel, band and tiles: a
        palette name, or ``"cycle"`` for the colour the slide's number picks.

        The first line of the slide, before any tiles. The ``accent``
        directive sets the accent of every later slide.
        """
        self._slide_accent_color = self._accent_color(color)

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return a copy of the backdrop of the current kind of slide."""
        if self.current_slide.is_cover:
            return self._backdrop(True, None, None, None, None).copy()
        return self._backdrop(
            False,
            self._slide_panels,
            self._title_corner,
            self._slide_accent(),
            self._section,
        ).copy()

    @functools.cache
    def _backdrop(
        self,
        is_cover: bool,
        panels: str | None,
        title_corner: str | None,
        accent: str | None,
        section: str | None,
    ) -> Group:
        """Return a slide backdrop: the mat and the card, and on a content slide
        the panels, the window marks and the section label.
        """
        W, H = config.slide_width, config.slide_height
        left, right, top, bottom = self._card()
        group = Group(anchor="top-left")
        group.add(Rectangle(W, H, fill_color="concrete.mat"))
        group.add(
            Rectangle(
                right - left,
                top - bottom,
                corner_radius=self.card_radius,
                fill_color="concrete.card",
            )
        )
        if is_cover:
            return group

        split_x = self._split_x()
        radius = self.card_radius
        rule = {"stroke_color": "concrete.hairline", "stroke_width": _HAIRLINE}
        marks_color = "concrete.ink"
        label_color = "concrete.muted"
        if panels == "full" and title_corner == "top-left":
            rule_y = top - self.strip_height - self.top_title_height - 0.25
            group.add(Line((left, rule_y), (right, rule_y), **rule))
        elif panels == "split":
            group.add(Line((split_x, top), (split_x, bottom), **rule))
        elif panels == "panel":
            group.add(
                Rectangle(
                    right - split_x,
                    top - bottom,
                    pos=((split_x + right) / 2, 0),
                    corner_radius={"top-right": radius, "bottom-right": radius},
                    fill_color=accent,
                )
            )
            marks_color = "concrete.ink_on_accent"
        elif panels == "band":
            on_top = title_corner == "bottom-left"
            corners = (
                ("top-left", "top-right") if on_top else ("bottom-left", "bottom-right")
            )
            center_y = (
                top - self.band_height / 2 if on_top else bottom + self.band_height / 2
            )
            group.add(
                Rectangle(
                    right - left,
                    self.band_height,
                    pos=(0, center_y),
                    corner_radius={corner: radius for corner in corners},
                    fill_color=accent,
                )
            )
            if on_top:
                marks_color = label_color = "concrete.ink_on_accent"

        for mark in _window_marks(right - self.padding, self._strip_y(), marks_color):
            group.add(mark)
        if section:
            for piece in self._label(
                section.upper(),
                x=left + self.padding,
                y=self._strip_y(),
                side="left",
                color=label_color,
                font=config.get("footer.font"),
                fontsize=config.get("footer.fontsize"),
            ):
                group.add(piece)
        return group

    # --- Cover --------------------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: a title cover, or a section divider when ``props``
        carries a ``section``.
        """
        if props.get("section") is not None:
            members = self._section_cover(title, props)
        else:
            members = self._title_cover(title, props)
        self.current_slide.add(members)
        return members

    def _cover_title(self, title: str, max_width: float, **placement) -> Text:
        fontsize = config.get("cover.title.fontsize")
        return Text(
            title,
            case="upper",
            font=config.get("cover.title.font"),
            fontsize=fontsize,
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            max_width=max_width,
            line_gap=0.1 * fontsize * _PT_TO_CM,
            **placement,
        )

    def _title_cover(self, title: str, props: dict) -> Group:
        """Build the title cover: the title across the top, a waveform, and a
        lower band holding the image panel, the subtitle, a rule and the
        author and date labels.
        """
        left, right, top, bottom = self._card()
        inner_left, inner_right = left + self.padding, right - self.padding
        inner_top, inner_bottom = top - self.strip_height + 0.12, bottom + self.padding
        accent = self._slide_accent()

        elements: list[Element] = _window_marks(
            inner_right, self._strip_y(), "concrete.ink"
        )
        lower_top = bottom + 3.05
        title_text = self._cover_title(
            title, max_width=11.4, pos=(inner_left, inner_top), anchor="top-left"
        )
        self.fit_text_height([title_text], inner_top - lower_top - 0.35)
        elements.append(title_text)
        waveform_width = 3.6
        elements.append(
            Waveform(waveform_width, 1.0, seed=3, fill_color=accent).move_to(
                (inner_right - waveform_width / 2, lower_top - 0.4)
            )
        )
        text_left = inner_left
        image = props.get("image")
        if image is not None:
            panel_width = 4.4
            elements.append(
                self._filled_image(
                    image,
                    Region.from_vertices(
                        (inner_left, lower_top),
                        (inner_left + panel_width, inner_bottom),
                    ),
                )
            )
            text_left = inner_left + panel_width + 0.55

        subtitle = props.get("subtitle")
        if subtitle is not None:
            elements.append(
                Text(
                    _stacked_lines(subtitle),
                    font=config.get("cover.subtitle.font"),
                    fontsize=config.get("cover.subtitle.fontsize"),
                    weight=config.get("cover.subtitle.fontweight"),
                    fill_color=config.get("cover.subtitle.color"),
                    max_width=inner_right - waveform_width - 0.6 - text_left,
                    pos=(text_left, lower_top),
                    anchor="top-left",
                )
            )
        rule_y = inner_bottom + 0.75
        elements.append(
            Line(
                (text_left, rule_y),
                (inner_right, rule_y),
                stroke_color="concrete.hairline",
                stroke_width=_HAIRLINE,
            )
        )

        label_y = inner_bottom + 0.2
        label_style = {
            "color": config.get("cover.author.color"),
            "font": config.get("cover.author.font"),
            "fontsize": config.get("cover.author.fontsize"),
        }
        author_x = text_left
        for author in _as_list(props.get("author")):
            labels = self._label(
                author, x=author_x, y=label_y, side="left", **label_style
            )
            author_x += labels[0].get_width() + 0.2
            elements += labels
        date = props.get("date")
        if date is not None:
            date = ", ".join(_as_list(date))
            labels = self._label(
                date, x=inner_right, y=label_y, side="right", **label_style
            )
            date_left = labels[0].pos.x - labels[0].get_width() / 2
            elements += labels
            elements.append(
                _sparkle((date_left - 0.3, label_y), 0.15, label_style["color"])
            )

        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices(
                (text_left, lower_top), (inner_right, rule_y + 0.3)
            )
            elements += self.cover_logos(logos, frame)
        return Group(children=elements)

    def _section_cover(self, title: str, props: dict) -> Group:
        """Build a section divider: the title huge in the bottom-left corner,
        and an accent panel at the right holding the section's index, a
        waveform and the section label.
        """
        left, right, top, bottom = self._card()
        inner_left, inner_right = left + self.padding, right - self.padding
        inner_top, inner_bottom = top - self.strip_height, bottom + self.padding
        split_x = self._split_x()
        panel_left = split_x + self.padding
        accent = self._slide_accent()
        ink = "concrete.ink_on_accent"

        elements: list[Element] = [
            Rectangle(
                right - split_x,
                top - bottom,
                pos=((split_x + right) / 2, 0),
                corner_radius={
                    "top-right": self.card_radius,
                    "bottom-right": self.card_radius,
                },
                fill_color=accent,
            )
        ]
        elements += _window_marks(inner_right, self._strip_y(), ink)
        index_size = 120.0
        elements.append(
            Text(
                f"{self._section_count:02d}",
                font=config.get("cover.title.font"),
                fontsize=index_size,
                weight=900,
                fill_color=ink,
                pos=(panel_left, inner_top),
                anchor="top-left",
            )
        )
        elements.append(
            Waveform(
                right - split_x - 2 * self.padding,
                0.75,
                seed=self._section_count,
                fill_color=ink,
            ).move_to(((split_x + right) / 2, inner_bottom + 1.35))
        )
        elements += self._label(
            str(props["section"]).upper(),
            x=panel_left,
            y=inner_bottom + 0.2,
            side="left",
            color=ink,
            font=config.get("footer.font"),
            fontsize=config.get("footer.fontsize"),
        )

        title_room = inner_top - inner_bottom
        subtitle = props.get("subtitle")
        if subtitle is not None:
            subtitle_text = Text(
                _stacked_lines(subtitle),
                font=config.get("cover.subtitle.font"),
                fontsize=config.get("cover.subtitle.fontsize"),
                weight=config.get("cover.subtitle.fontweight"),
                fill_color="concrete.muted",
                max_width=split_x - self.padding - inner_left,
                pos=(inner_left, inner_top),
                anchor="top-left",
            )
            title_room -= subtitle_text.get_height() + 0.6
            elements.append(subtitle_text)
        title_text = self._cover_title(
            title,
            max_width=split_x - self.padding - inner_left,
            pos=(inner_left, inner_bottom),
            anchor="bottom-left",
        )
        self.fit_text_height([title_text], title_room)
        elements.append(title_text)
        return Group(children=elements)

    # --- Title and footer ---------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title: heavy condensed capitals in the
        title corner, the subtitle under them.
        """
        slide = self.current_slide
        title_region = self.layout.get("title")

        members = Group()

        if slide.title is not None:
            title_width = config.get("title.max_width")
            if title_width is None:
                title_width = title_region.width
            fontsize = (
                config.get("title.fontsize")
                if self._title_corner == "top-left"
                else config.get("concrete.bottom_title_fontsize")
            )
            title = Text(
                slide.title,
                case="upper",
                font=config.get("title.font"),
                fontsize=fontsize,
                weight=config.get("title.fontweight"),
                fill_color=config.get("title.color"),
                max_width=title_width,
                line_gap=0.12 * fontsize * _PT_TO_CM,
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

    def add_footer(self, show_total: bool = False) -> Group:
        """Build the current slide's footer: the page number in an outlined
        label after a four-pointed star, left of the window marks.
        """
        if show_total and self.total_slides is None:
            raise ValueError(
                "add_footer(show_total=True) needs a declared total in the presentation"
            )
        number = self.current_slide.number
        label = (
            f"{number:02d}/{self.total_slides:02d}" if show_total else f"{number:02d}"
        )
        color = config.get("footer.color")
        if self._slide_panels == "panel" or self._band_on_top():
            color = "concrete.ink_on_accent"
        right_x = self._card()[1] - self.padding - _window_marks_width() - 0.4
        y = self._strip_y()
        pieces = self._label(
            label,
            x=right_x,
            y=y,
            side="right",
            color=color,
            font=config.get("footer.font"),
            fontsize=config.get("footer.fontsize"),
        )
        label_left = right_x - pieces[0].get_width()
        pieces.append(_sparkle((label_left - 0.28, y), 0.14, color))
        return Group(children=pieces)

    # --- Content ------------------------------------------------------------
    def add_text(
        self,
        text: str,
        region: str = "active",
        *,
        floating: bool = False,
        align: HAlign | None = None,
        **text_kwargs,
    ) -> Text:
        """Add a wrapped :class:`Text` as the base does, inked dark on a
        region that lies on the accent colour.
        """
        if self._is_accent_region(self.resolve_region(region)):
            text_kwargs["fill_color"] = "concrete.ink_on_accent"
        return super().add_text(
            text, region, floating=floating, align=align, **text_kwargs
        )

    def add_bullet_item(
        self, text: str, *, region: str = "active", **item_kwargs
    ) -> Group:
        """Add one bullet item as the base does, inked dark on a region that
        lies on the accent colour.
        """
        if self._is_accent_region(self.resolve_region(region)):
            item_kwargs["color"] = "concrete.ink_on_accent"
            item_kwargs["fill_color"] = "concrete.ink_on_accent"
        return super().add_bullet_item(text, region=region, **item_kwargs)

    def add_table(
        self,
        rows: list | str,
        options: str = "",
        region: str = "active",
        **table_kwargs,
    ) -> Table:
        """Create a :class:`~mate.elements.table.Table` spanning a region and
        add it to the region and the slide, its header row filled with the
        slide's accent; on a region that lies on the accent colour, the header
        is the card colour and the cells take the dark ink.

        ``options`` is a table fence's verbatim property text; see
        :meth:`resolve_table_options`.
        """
        if self._is_accent_region(self.resolve_region(region)):
            table_kwargs = {
                "color": "concrete.ink_on_accent",
                "rule_color": "concrete.ink_on_accent",
                "header_color": "concrete.ink",
                "header_bg_color": "concrete.card",
                **table_kwargs,
            }
        else:
            table_kwargs = {"header_bg_color": self._slide_accent(), **table_kwargs}
        table_kwargs.setdefault("width", "100%")
        target_region, kwargs = self.resolve_table_options(
            options, region, table_kwargs
        )
        el = Table(rows, **kwargs)
        el.indent = self.content_indent
        self.current_slide.add(el)
        target_region.add(el)
        return el

    def add_tiles(self, blocks: list[Block], args: str) -> NumberedTiles:
        """Render a ``markdown tiles`` body, a list, as a grid of numbered tiles.

        Each list item is one tile, its text set small under a two-digit
        number; a numbered list starts counting at its first number. ``args``
        takes ``region``, ``color`` (a palette name, or a list of them cycled
        over the tiles; the slide's accent by default) and ``columns`` (tiles
        per row; as many 3 cm tiles as fit by default). On a region that lies
        on the accent colour the tiles drop their blocks and keep the numbers
        and texts, split by hairlines.
        """
        props = eval_props(args)
        region = props.pop("region", "active")
        color = props.pop("color", None)
        columns = props.pop("columns", None)
        if props:
            raise ValueError(
                f"tiles: unknown option(s) {', '.join(map(repr, props))}; "
                "the options are region, color and columns"
            )
        if len(blocks) != 1 or not isinstance(blocks[0], (BulletList, OrderedList)):
            raise ValueError("tiles: the body is one list, an item per tile")
        items = []
        for item in blocks[0].items:
            if len(item.blocks) != 1 or not isinstance(item.blocks[0], Paragraph):
                raise ValueError(
                    "tiles: each list item holds one paragraph, the tile's text"
                )
            items.append(inlines_to_markdown(item.blocks[0].inlines))

        target_region = self.resolve_region(region)
        if color is None:
            colors = [self._slide_accent()]
        else:
            colors = [color] if isinstance(color, str) else list(color)
        tiles = NumberedTiles(
            items,
            width=target_region.width - self.content_indent,
            colors=colors,
            columns=columns,
            start=blocks[0].start if isinstance(blocks[0], OrderedList) else 1,
            bare=self._is_accent_region(target_region),
        )
        tiles.indent = self.content_indent
        self.current_slide.add(tiles)
        target_region.add(tiles)
        return tiles

    def waveform(
        self,
        region: str = "active",
        *,
        width: float = 3.2,
        height: float = 0.8,
        floating: bool = False,
        pos: VecLike | None = None,
        anchor: Anchor = "center",
        align: HAlign | None = None,
        fill_color: str | None = None,
        id=None,
    ) -> Waveform:
        """Add a waveform mark to a region and the slide.

        ``width`` and ``height`` are its extent in cm, ``fill_color`` its
        colour (the slide's accent by default, the dark ink on a region that
        lies on the accent colour). With ``floating=True`` it is not stacked:
        its ``anchor`` point sits at ``pos``. Setting ``pos`` without it raises
        :class:`ValueError`.
        """
        if pos is not None and not floating:
            raise ValueError("waveform: pass floating=True to set 'pos'.")
        target_region = self.resolve_region(region)
        if fill_color is None:
            fill_color = (
                "concrete.ink_on_accent"
                if self._is_accent_region(target_region)
                else self._slide_accent()
            )
        mark = Waveform(
            width,
            height,
            seed=self.current_slide.number or 0,
            fill_color=fill_color,
            id=id,
        )
        mark.set_align(align)
        mark.indent = self.content_indent
        self.current_slide.add(mark)
        if floating:
            mark.set_anchor(anchor)
            if pos is not None:
                mark.move_to(pos)
        else:
            target_region.add(mark)
        return mark

    def image_panel(self, path: str, region: str = "active", *, id=None) -> Image:
        """Fill a region with an image, cropped about its centre to the
        region's proportions.

        The image takes the whole region: anything else stacked in the same
        region runs past it.
        """
        target_region = self.resolve_region(region)
        panel = self._filled_image(path, target_region, id=id)
        self.current_slide.add(panel)
        target_region.add(panel)
        return panel

    def _filled_image(self, path: str, region: Region, id=None) -> Image:
        """Return an image of ``region``'s size centred on it, cropped about its
        centre to the region's proportions.
        """
        natural = Image(path)
        image_aspect = natural.get_width() / natural.get_height()
        region_aspect = region.width / region.height
        if image_aspect > region_aspect:
            share = region_aspect / image_aspect
            crop = ((1 - share) / 2, 0.0, share, 1.0)
        else:
            share = image_aspect / region_aspect
            crop = (0.0, (1 - share) / 2, 1.0, share)
        return Image(
            path,
            width=region.width,
            height=region.height,
            crop=crop,
            pos=region.center,
            id=id,
        )
