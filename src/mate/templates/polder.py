"""Polder template: Black lines split the page into rectangles, some in bright colors.

Dark rules split the page into rectangular cells, a few flooded with a flat
accent. Each slide kind has its own partition of the page: ``cover``,
``content`` (the default), ``statement`` (the title is the statement, large),
``metrics`` (the title band over one full-width cell) and ``image`` (a tall
cell on the right for a picture).
Directives: ``partition:`` sets the partition of the slides that follow,
``accent:`` the palette colour of their accent cells, and ``image:`` fills the
large cell of a cover.
Commands: ``> partition`` (the first line of a slide) and ``> accent`` change
one slide; ``> cells`` splits a cell into ruled sub-cells, ``> metrics`` sets a
row of coloured cells holding one big number each, and ``> cell image`` fills a
cell edge to edge with a picture.
Colours: full palette + ``polder.*`` (paper, rule, accent, accent_light).
Config: ``polder.rule_width``, ``polder.padding``, ``polder.statement_fontsize``,
``polder.metric_fontsize``, ``polder.metric_fills``; tables are ruled grids
under a header in ``polder.accent_light``.
Fonts: Archivo (titles in its semi-condensed ExtraBold), IBM Plex Mono for
labels.
Footer: the page number, in the accent cell of each partition.
Defines: ``background``, ``on_slide_start``, ``add_cover``, ``add_title``,
``add_footer``.
"""

from __future__ import annotations

import functools
from typing import NamedTuple

from ..composition.layout import Region
from ..config import config
from ..core.directive import Directive
from ..core.element import Anchor
from ..core.registry import IDKey
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.image import Image
from ..elements.shapes import Rectangle
from ..elements.spacing import VSpace
from ..elements.text import Text


class _Cell(NamedTuple):
    """One rectangle of a partition, between its rules.

    ``region`` is the layout region placed inside it, ``None`` for a cell
    holding nothing. ``fill`` is a palette colour, ``"accent"`` for the
    slide's accent, or ``None`` for bare paper.
    """

    region: str | None
    left: float
    top: float
    right: float
    bottom: float
    fill: str | None = None


def _ink_on(fill: str) -> str:
    """Return the palette colour text takes on ``fill``: ink on a light fill,
    paper on a dark one.
    """
    digits = config.colors.get(fill).lstrip("#")
    if len(digits) in (3, 4):
        digits = "".join(digit * 2 for digit in digits)
    red, green, blue = (int(digits[i : i + 2], 16) / 255 for i in (0, 2, 4))
    lightness = 0.299 * red + 0.587 * green + 0.114 * blue
    return "black" if lightness > 0.55 else "polder.paper"


class PresentationTemplate(PresentationTemplateBase):
    margin = 0.75  # paper between the slide edge and the outer rule
    band = 1.65  # height of the title band, and side of the accent square
    title_stretch = 87.5  # glyph width of titles and big numbers, in percent
    partitions = ("content", "statement", "metrics", "image")
    fonts = ["Archivo", "IBM Plex Mono"]
    directive_properties = {
        "partition": "the cell partition of the next slide: content, statement, "
        "metrics or image",
        "accent": "the fill of the next slide's accent cells, a palette name",
        "image": "an image filling the large cell of the cover",
    }

    commands = {
        "partition": "the layout of this slide: content, statement, metrics or image",
        "accent": "the palette colour of this slide's accent cells",
        "cells": "ruled sub-cells of a cell, each a region",
        "metrics": "a row of cells, each a big number over its label",
        "cell_image": "an image filling a cell edge to edge",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#161815",
                "darkest_gray": "#262924",
                "darker_gray": "#363a33",
                "dark_gray": "#565b52",
                "gray": "#9ea397",
                "lighter_gray": "#c9cdc3",
                "lightest_gray": "#d8dbd2",
                "white": "#f3f4ef",
                "red": "#c4344f",
                "orange": "#e3843a",
                "yellow": "#d6dc45",
                "green": "#1d6a4f",
                "aqua": "#2f8a84",
                "blue": "#2340c2",
                "purple": "#9d8ce6",
                "polder.paper": "#e5e7e0",
                "polder.rule": "#161815",
                "polder.accent": "#2340c2",
                "polder.accent_light": "#d6dc45",
            }
        )

        config.set_multiple(
            {
                "text.font": "Archivo",
                "text.fontsize": 11.0,
                "text.line_gap": 0.16,
                "region.content.arrange_gap": 0.32,
                "title.font": "Archivo",
                "title.fontweight": 800,
                "title.fontsize": 20.0,
                "subtitle.font": "Archivo",
                "subtitle.fontsize": 13.0,
                "subtitle.color": "dark_gray",
                "h3.font": "Archivo",
                "h3.fontweight": 800,
                "h3.fontsize": 13.0,
                "h4.font": "Archivo",
                "h4.fontweight": 600,
                "h4.fontsize": 12.0,
                "h5.font": "Archivo",
                "h5.fontweight": 600,
                "h5.fontsize": 11.0,
                "h6.font": "Archivo",
                "h6.fontweight": 600,
                "h6.fontsize": 11.0,
                "cover.title.font": "Archivo",
                "cover.title.fontweight": 800,
                "cover.title.fontsize": 52.0,
                "cover.subtitle.font": "Archivo",
                "cover.subtitle.fontsize": 14.0,
                "cover.subtitle.color": "dark_gray",
                "cover.author.font": "IBM Plex Mono",
                "cover.author.fontsize": 10.0,
                "math.fontsize": 11.0,
                "table.font": "Archivo",
                "table.fontsize": 10.0,
                "table.header_fontweight": 600,
                "table.header_bg_color": "polder.accent_light",
                "table.rules": "grid",
                "table.rule_color": "polder.rule",
                "table.outer_rule_width": 0.035,
                "table.inner_rule_width": 0.035,
                "table.padding_x": 0.3,
                "table.padding_y": 0.2,
                "list.bullet.symbols": ["square", "dash", "square_outline"],
                "footer.font": "IBM Plex Mono",
                "footer.fontsize": 9.0,
                "polder.rule_width": 0.035,
                "polder.padding": 0.4,
                "polder.statement_fontsize": 28.0,
                "polder.metric_fontsize": 30.0,
                "polder.metric_fills": [
                    "polder.accent",
                    "polder.accent_light",
                    "purple",
                    "green",
                ],
            }
        )

        # The partition and accent ``#>`` directives set, and the ones the
        # current slide takes.
        self._deck_partition = "content"
        self._deck_accent = "polder.accent"
        self._partition = "content"
        self._accent = "polder.accent"
        # Region name -> (left, top, right, bottom) of the cell it sits in.
        self._cell_frames: dict[str, tuple[float, float, float, float]] = {}

    def setup_layout(self) -> None:
        anchors = {
            "cover_title": "bottom-left",
            "cover_date": "bottom-left",
            "cover_author": "bottom-left",
            "cover_image": "center",
            "image": "center",
            "number": "bottom-left",
        }
        for name, anchor in anchors.items():
            self.layout.add(name, Region((0.0, 0.0), 1.0, 1.0, anchor=anchor))

    # --- Partitions ---------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Record the partition and the accent of the slides that follow, then
        run the base directive handling.
        """
        partition = directive.get("partition")
        if partition is not None:
            self._deck_partition = self._checked_partition(partition)
        accent = directive.get("accent")
        if accent is not None:
            config.colors.get(accent)
            self._deck_accent = accent
        super().on_directive(directive)

    def on_slide_start(self) -> None:
        """Give the slide the deck's partition and accent, a cover the
        ``cover`` partition, and place the regions in its cells.
        """
        self._accent = self._deck_accent
        self._place_partition(
            "cover" if self.current_slide.is_cover else self._deck_partition
        )

    def partition(self, name: str) -> None:
        """Give this slide the partition ``name``: ``content``, ``statement``,
        ``metrics`` or ``image``.

        The slide's first line: the regions move to the new cells, and the
        title is built again in its new cell. Content added before it raises.
        """
        name = self._checked_partition(name)
        self.check_first_line("partition")
        self._place_partition(name)
        self.rebuild_title()

    def accent(self, color: str) -> None:
        """Fill the accent cells of this slide with the palette colour
        ``color``.
        """
        config.colors.get(color)
        self._accent = color

    def _checked_partition(self, name: str) -> str:
        """Return ``name``, raising when it is no partition of the template."""
        if name not in self.partitions:
            raise ValueError(
                f"partition: {name!r} is not a partition of the polder template; "
                f"use one of {', '.join(self.partitions)}"
            )
        return name

    def _place_partition(self, partition: str) -> None:
        """Make ``partition`` the slide's partition and place the regions in
        its cells.
        """
        self._partition = partition
        self._cell_frames = {}
        for cell in self._partition_cells(partition):
            if cell.region is not None:
                self._place_cell_region(cell, self.layout.get(cell.region))

    def background(self) -> Group:
        """Return the paper and the ruled cells of the slide's partition, its
        accent cells in the slide's accent.
        """
        return self._backdrop(self._partition, self._accent).copy()

    @functools.cache
    def _backdrop(self, partition: str, accent: str) -> Group:
        """Return the paper and the ruled cells of a partition."""
        W, H = config.slide_width, config.slide_height
        group = Group(anchor="top-left")
        group.add(Rectangle(W, H, fill_color="polder.paper"))
        for cell in self._partition_cells(partition):
            fill = accent if cell.fill == "accent" else cell.fill
            group.add(self._cell_rectangle(cell._replace(fill=fill)))
        return group

    def _partition_cells(self, partition: str) -> list[_Cell]:
        """Return the cells of a partition, inside the outer rule."""
        W, H = config.slide_width, config.slide_height
        left, right = -W / 2 + self.margin, W / 2 - self.margin
        top, bottom = H / 2 - self.margin, -H / 2 + self.margin
        width, height = right - left, top - bottom
        band_bottom = top - self.band

        if partition == "cover":
            column_x = left + 0.665 * width
            row_y = bottom + 0.35 * height
            date_x = left + 0.25 * width
            corner_y = top - 0.24 * height
            return [
                _Cell("cover_title", left, top, column_x, row_y),
                _Cell("cover_date", left, row_y, date_x, bottom),
                _Cell("cover_author", date_x, row_y, column_x, bottom),
                _Cell(None, column_x, top, right, corner_y, "polder.accent_light"),
                _Cell("cover_image", column_x, corner_y, right, bottom, "accent"),
            ]
        if partition == "statement":
            column_x = left + 0.645 * width
            note_y = top - 0.3 * height
            return [
                _Cell("number", left, top, left + self.band, band_bottom, "accent"),
                _Cell(None, left, band_bottom, left + self.band, bottom),
                _Cell("title", left + self.band, top, column_x, bottom),
                _Cell(None, column_x, top, right, note_y, "polder.accent_light"),
                _Cell("content", column_x, note_y, right, bottom),
            ]
        if partition == "image":
            column_x = left + 0.6 * width
            return [
                _Cell("title", left, top, column_x - self.band, band_bottom),
                _Cell(
                    "number", column_x - self.band, top, column_x, band_bottom, "accent"
                ),
                _Cell("content", left, band_bottom, column_x, bottom),
                _Cell("image", column_x, top, right, bottom, "polder.accent_light"),
            ]
        square_x = right - self.band
        cells = [
            _Cell("title", left, top, square_x, band_bottom),
            _Cell("number", square_x, top, right, band_bottom, "accent"),
        ]
        if partition == "metrics":
            return cells + [_Cell("content", left, band_bottom, right, bottom)]
        block_y = bottom + 0.3 * height
        return cells + [
            _Cell("content", left, band_bottom, square_x, bottom),
            _Cell(None, square_x, band_bottom, right, block_y),
            _Cell(None, square_x, block_y, right, bottom, "polder.accent_light"),
        ]

    def _cell_rectangle(self, cell: _Cell) -> Rectangle:
        """Return a cell drawn as a rectangle: its fill, ruled all round."""
        fill = {"fill_opacity": 0} if cell.fill is None else {"fill_color": cell.fill}
        return Rectangle(
            cell.right - cell.left,
            cell.top - cell.bottom,
            pos=((cell.left + cell.right) / 2, (cell.top + cell.bottom) / 2),
            stroke_color="polder.rule",
            stroke_width=config.get("polder.rule_width"),
            **fill,
        )

    def _place_cell_region(self, cell: _Cell, region: Region) -> Region:
        """Fit ``region`` inside ``cell``, inset by ``polder.padding`` (half of
        it above and below in a cell no taller than the title band), and
        record the cell's frame under the region's name.
        """
        padding = config.get("polder.padding")
        inset_y = padding / 2 if cell.top - cell.bottom <= self.band + 1e-9 else padding
        self._cell_frames[cell.region] = (cell.left, cell.top, cell.right, cell.bottom)
        return (
            region.set_center(
                ((cell.left + cell.right) / 2, (cell.top + cell.bottom) / 2)
            )
            .set_width(cell.right - cell.left - 2 * padding)
            .set_height(cell.top - cell.bottom - 2 * inset_y)
        )

    def _cell_frame(
        self, region: str, command: str
    ) -> tuple[float, float, float, float]:
        """Return the frame of the cell holding ``region``; raise naming
        ``command`` when the region is no cell of the current slide.
        """
        target = self.resolve_region(region)
        for name, frame in self._cell_frames.items():
            if self.layout.regions.get(name) is target:
                return frame
        raise ValueError(
            f"{command}: region {region!r} is not a cell of this slide; its cells "
            f"are {', '.join(self._cell_frames)}"
        )

    # --- Cell commands ------------------------------------------------------
    def cells(
        self,
        template: list[list[str]],
        region: str = "active",
        *,
        width_ratios: list[float] | None = None,
        height_ratios: list[float] | None = None,
        fills: dict[str, str] | None = None,
        anchors: dict[str, Anchor] | None = None,
    ) -> dict[str, Region]:
        """Split a cell into ruled sub-cells, each a region of its own.

        ``region`` names the cell to split: a cell of the slide's partition or
        of an earlier ``> cells``. ``template``, ``width_ratios`` and
        ``height_ratios`` are those of :meth:`create_grid`, and the sub-cells
        share their rules. ``fills`` maps a label to the palette colour that
        floods its sub-cell, ``anchors`` a label to the anchor its content
        sits at. Each sub-cell enters the layout under its label, inset by
        ``polder.padding``. Returns the ``label -> Region`` mapping.
        """
        left, top, right, bottom = self._cell_frame(region, "cells")
        target = self.resolve_region(region)
        frame = Region.from_vertices(
            (left, top),
            (right, bottom),
            anchor=target.anchor,
            arrange_gap=target.arrange_gap,
        )
        subregions = frame.grid(
            template, width_ratios=width_ratios, height_ratios=height_ratios
        )
        fills = fills or {}
        anchors = anchors or {}
        unknown = sorted((set(fills) | set(anchors)) - set(subregions))
        if unknown:
            raise ValueError(
                f"cells: {', '.join(map(repr, unknown))} not among the labels of "
                f"the template ({', '.join(map(repr, subregions))})"
            )

        rectangles = Group(z_order=-1)
        for label, sub in subregions.items():
            cell = _Cell(
                label,
                sub.left.x,
                sub.top.y,
                sub.right.x,
                sub.bottom.y,
                fills.get(label),
            )
            rectangles.add(self._cell_rectangle(cell))
            self._place_cell_region(cell, sub)
            if label in anchors:
                sub.set_anchor(anchors[label])
            self.layout.add(label, sub)
        self.current_slide.add(rectangles)
        return subregions

    def metrics(
        self,
        values: list[tuple[str, str]],
        region: str = "active",
        *,
        fills: list[str] | None = None,
    ) -> Group:
        """Set a row of cells, each a big number over its label.

        ``values`` lists ``(number, label)`` pairs; their cells split the cell
        ``region`` names into equal columns. The upper part of each column is
        flooded with its fill and carries the number on one line at its lower
        left; the label sits in the cell below. ``fills`` gives one palette colour per
        pair, and defaults to the ``polder.metric_fills`` cycle.
        """
        if not values or any(
            not isinstance(pair, (list, tuple)) or len(pair) != 2 for pair in values
        ):
            raise ValueError(
                "metrics: give a list of (number, label) pairs, as in "
                '[("+38%", "rides a week"), ("4.1 °C", "spread")]'
            )
        if fills is None:
            cycle = config.get("polder.metric_fills")
            fills = [cycle[i % len(cycle)] for i in range(len(values))]
        elif len(fills) != len(values):
            raise ValueError(
                f"metrics: {len(fills)} fills for {len(values)} values; give one "
                "fill per value"
            )

        left, top, right, bottom = self._cell_frame(region, "metrics")
        padding = config.get("polder.padding")
        column_width = (right - left) / len(values)
        split_y = bottom + 0.42 * (top - bottom)

        rectangles = Group(z_order=-1)
        members = Group()
        for index, ((number, label), fill) in enumerate(zip(values, fills)):
            x0 = left + index * column_width
            x1 = x0 + column_width
            rectangles.add(
                self._cell_rectangle(_Cell(None, x0, top, x1, split_y, fill))
            )
            rectangles.add(self._cell_rectangle(_Cell(None, x0, split_y, x1, bottom)))
            members.add(
                Text(
                    str(number).replace(" ", "\u00a0"),
                    font=config.get("title.font"),
                    fontsize=config.get("polder.metric_fontsize"),
                    weight=config.get("title.fontweight"),
                    fill_color=_ink_on(fill),
                    stretch=self.title_stretch,
                    letter_spacing=-0.01,
                    max_width=column_width - 2 * padding,
                    pos=(x0 + padding, split_y + padding),
                    anchor="bottom-left",
                )
            )
            members.add(
                Text(
                    str(label),
                    max_width=column_width - 2 * padding,
                    line_gap=0.12,
                    pos=(x0 + padding, split_y - padding),
                    anchor="top-left",
                )
            )
        members.add(rectangles)
        self.current_slide.add(members)
        return members

    def cell_image(
        self, path: str, region: str = "image", *, id: IDKey | None = None
    ) -> Image:
        """Fill the cell ``region`` names edge to edge with the image at
        ``path``, cropped to the cell's shape around the picture's centre.
        """
        left, top, right, bottom = self._cell_frame(region, "cell image")
        rule_width = config.get("polder.rule_width")
        width = right - left - rule_width
        height = top - bottom - rule_width
        natural = Image(path)
        picture_aspect = natural.get_width() / natural.get_height()
        cell_aspect = width / height
        if picture_aspect > cell_aspect:
            share = cell_aspect / picture_aspect
            crop = ((1 - share) / 2, 0.0, share, 1.0)
        else:
            share = picture_aspect / cell_aspect
            crop = (0.0, (1 - share) / 2, 1.0, share)
        image = Image(
            path,
            width=width,
            height=height,
            crop=crop,
            pos=((left + right) / 2, (top + bottom) / 2),
            id=id,
        )
        self.current_slide.add(image)
        return image

    # --- Cover, title, footer -----------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the title and subtitle in the large cell, the date
        and the author in the two cells below, the logos in the author's cell,
        and the ``image`` property filling the accent cell.
        """
        members = Group()
        title_region = self.layout.get("cover_title")
        pieces = [
            Text(
                title,
                font=config.get("cover.title.font"),
                fontsize=config.get("cover.title.fontsize"),
                weight=config.get("cover.title.fontweight"),
                fill_color=config.get("cover.title.color"),
                stretch=self.title_stretch,
                letter_spacing=-0.01,
                max_width=title_region.width,
                line_gap=0.15,
            )
        ]
        pieces += [
            Text(
                line,
                font=config.get("cover.subtitle.font"),
                fontsize=config.get("cover.subtitle.fontsize"),
                weight=config.get("cover.subtitle.fontweight"),
                fill_color=config.get("cover.subtitle.color"),
                max_width=title_region.width,
            )
            for line in self._cover_lines(props.get("subtitle"))
        ]
        gap = 0.55
        title_region.set_arrange_gap(gap)
        self.fit_text_height(pieces, title_region.height - gap * (len(pieces) - 1))
        for piece in pieces:
            title_region.add(piece)
            members.add(piece)

        for key in ("date", "author"):
            region = self.layout.get(f"cover_{key}")
            region.set_arrange_gap(0.15)
            for item in self._cover_lines(props.get(key)):
                line = Text(
                    item,
                    font=config.get("cover.author.font"),
                    fontsize=config.get("cover.author.fontsize"),
                    weight=config.get("cover.author.fontweight"),
                    fill_color=config.get("cover.author.color"),
                    max_width=region.width,
                )
                region.add(line)
                members.add(line)

        logos = props.get("logos")
        if logos is not None:
            for logo in self.cover_logos(logos, self.layout.get("cover_author")):
                members.add(logo)

        self.current_slide.add(members)
        image = props.get("image")
        if image:
            self.cell_image(image, region="cover_image")
        return members

    @staticmethod
    def _cover_lines(value: str | list[str] | None) -> list[str]:
        """Return the lines of a cover property: none, its text, or one per
        item of a list.
        """
        if not value:
            return []
        return [value] if isinstance(value, str) else list(value)

    def add_title(self) -> Group:
        """Build the title in the title cell: the statement itself, large, on a
        ``statement`` slide, the band title on the others. The subtitle sits
        under a statement and opens the content cell elsewhere.
        """
        slide = self.current_slide
        title_region = self.layout.get("title")
        statement = self._partition == "statement"

        members = Group()

        if slide.title is not None:
            title_width = config.get("title.max_width")
            if title_width is None:
                title_width = title_region.width
            title = Text(
                slide.title,
                font=config.get("title.font"),
                fontsize=config.get(
                    "polder.statement_fontsize" if statement else "title.fontsize"
                ),
                weight=config.get("title.fontweight"),
                fill_color=config.get("title.color"),
                stretch=self.title_stretch,
                letter_spacing=-0.01,
                max_width=title_width,
                line_gap=0.24 if statement else 0.12,
            )
            title_region.add(title)
            members.add(title)

        if slide.subtitle is not None:
            subtitle_region = title_region if statement else self.layout.get("content")
            subtitle_width = config.get("subtitle.max_width")
            if subtitle_width is None:
                subtitle_width = subtitle_region.width
            subtitle = Text(
                slide.subtitle,
                font=config.get("subtitle.font"),
                fontsize=config.get("subtitle.fontsize"),
                weight=config.get("subtitle.fontweight"),
                fill_color=config.get("subtitle.color"),
                max_width=subtitle_width,
            )
            if statement and slide.title is not None:
                subtitle_region.add(VSpace(0.35))
            subtitle_region.add(subtitle)
            members.add(subtitle)

        slide.add(members)
        return members

    def add_footer(self, show_total: bool = False) -> Group:
        """Build and return the page number, two digits at the lower left of
        the slide's accent cell, in ink or paper, whichever reads on the
        accent.
        """
        number = self.current_slide.number
        if show_total and self.total_slides is None:
            raise ValueError(
                "add_footer(show_total=True) needs a declared total in the presentation"
            )
        label = (
            f"{number:02d}/{self.total_slides:02d}" if show_total else f"{number:02d}"
        )
        region = self.layout.get("number")
        return Group(
            [
                Text(
                    label,
                    font=config.get("footer.font"),
                    fontsize=config.get("footer.fontsize"),
                    weight=config.get("footer.fontweight"),
                    fill_color=_ink_on(self._accent),
                    pos=region.get_anchor_point("bottom-left"),
                    anchor="bottom-left",
                )
            ]
        )
