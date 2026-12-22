"""Raster template: Title on the left, content on the right.

Every page shares one grid: a narrow left column and a wide right column
inside equal margins, both hung from the same top line. A content slide sets
its title and subtitle in the left column, its page number at the foot of that
column and its content in the right column, under a hairline across the top
margin. ``> wide`` on the first line of a slide moves the title to the top and
gives the content both columns. A ``section:`` directive opens an uncounted
page with the section number in the left column and the section name in the
right. The cover sets the dates at the top of the left column, the authors at
its foot, and the title and subtitle in the right column.
Colours: black, the grays, white and red + ``raster.*`` (paper, ink, gray,
accent).
Fonts: Chivo, which also sets the upright letters, the digits and the
points of a formula.
Footer: the page number at the foot of the left column.
Defines: ``background``, ``add_cover``, ``add_title``, ``add_footer``,
``on_directive``, ``add_table``, ``wide``.
"""

from __future__ import annotations

import functools

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.directive import Directive
from ..core.element import Element
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.shapes import Line, Rectangle
from ..elements.table import Table
from ..elements.text import Text


class RasterTable(Table):
    """A table with a heavy rule above the header and a hairline under every
    row, the rules ending level with the text of the outer columns.
    """

    def build_rules(self) -> list[Element]:
        """Return the rule above the table, ``outer_rule_width`` wide, and
        one rule under each row, ``inner_rule_width`` wide. A rule under a
        row joins the reveal segment of that row.
        """
        if self.rules == "none":
            return []
        left = self.padding_x
        right = self.column_edges[-1] - self.padding_x
        members: list[Element] = [
            Line(
                (left, 0.0),
                (right, 0.0),
                stroke_color=self.rule_color,
                stroke_width=self.outer_rule_width,
            )
        ]
        for index in range(len(self.cells)):
            y = self.row_edges[index + 1]
            rule = Line(
                (left, y),
                (right, y),
                stroke_color=self.rule_color,
                stroke_width=self.inner_rule_width,
            )
            members.append(rule)
            self.reveal_segments[self.row_segments[index]].append(rule)
        return members


class PresentationTemplate(PresentationTemplateBase):
    margin = 0.8  # margin on the four sides of every page
    top_line_drop = 0.5  # distance from the top margin to the top of the type
    left_column_share = 0.27  # share of the slide width left of the content
    gutter = 0.45  # space between the two columns
    wide_title_height = 1.2  # room of the title above the content of a wide slide
    footer_height = 0.7  # foot of the left column, kept clear on a wide slide
    hairline_width = 0.012
    fonts = ["Chivo"]
    directive_properties = {
        "section": "open a section page: its number at the left, this name beside it",
    }
    commands = {
        "wide": "set the title on top and give the content both columns",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#0d0d0d",
                "darkest_gray": "#262624",
                "darker_gray": "#3d3d3a",
                "dark_gray": "#5c5b57",
                "gray": "#8b8a85",
                "lighter_gray": "#c9c8c2",
                "lightest_gray": "#e4e3dd",
                "white": "#f5f4f0",
                "red": "#d7301f",
                "raster.paper": "#f5f4f0",
                "raster.ink": "#0d0d0d",
                "raster.gray": "#77766f",
                "raster.accent": "#d7301f",
            }
        )

        font = "Chivo"
        config.set_multiple(
            {
                "typst.preamble": (
                    "#show math.equation: set text(font: ("
                    f'(name: "{font}", covers: regex("[A-Za-z0-9., ]")), '
                    '"New Computer Modern Math"))'
                ),
                "text.font": font,
                "text.fontsize": 10.5,
                "text.line_gap": 0.24,
                "region.content.arrange_gap": 0.4,
                "title.font": font,
                "title.fontweight": 700,
                "title.fontsize": 11.5,
                "subtitle.font": font,
                "subtitle.fontsize": 9.0,
                "subtitle.color": "raster.gray",
                "h3.font": font,
                "h3.fontweight": 700,
                "h3.fontsize": 10.5,
                "h4.font": font,
                "h4.fontweight": 700,
                "h4.fontsize": 10.5,
                "h5.font": font,
                "h5.fontweight": 700,
                "h5.fontsize": 9.0,
                "h6.font": font,
                "h6.fontweight": 700,
                "h6.fontsize": 9.0,
                "cover.title.font": font,
                "cover.title.fontweight": 700,
                "cover.title.fontsize": 30.0,
                "cover.title.color": "raster.ink",
                "cover.subtitle.font": font,
                "cover.subtitle.fontweight": 300,
                "cover.subtitle.fontsize": 15.0,
                "cover.subtitle.color": "raster.ink",
                "cover.author.font": font,
                "cover.author.fontsize": 8.5,
                "cover.author.color": "raster.ink",
                "math.fontsize": 10.5,
                "math.align": "left",
                "table.fontsize": 9.5,
                "table.header_fontweight": 700,
                "table.outer_rule_width": 0.045,
                "table.inner_rule_width": 0.012,
                "table.padding_x": 0.28,
                "table.padding_y": 0.17,
                "list.bullet.symbols": ["dash", "square", "dash"],
                "list.bullet.scale": 0.5,
                "list.bullet.gap": 0.22,
                "list.bullet.dash_thickness": 0.03,
                "footer.font": font,
                "footer.fontweight": 300,
                "footer.fontsize": 9.0,
                "footer.color": "raster.ink",
            }
        )

        self._section_count = 0
        self._slide_kind = "content"
        self._next_slide_kind = "content"

    # --- Grid ---------------------------------------------------------------
    def _columns(self) -> tuple[float, float, float, float]:
        """Return the grid: the left edge of the left column, the left edge
        of the right column, the right edge of the right column, and the top
        line both columns hang from.
        """
        W, H = config.slide_width, config.slide_height
        left = -W / 2 + self.margin
        content_left = -W / 2 + self.left_column_share * W
        return (
            left,
            content_left,
            W / 2 - self.margin,
            H / 2 - self.margin - self.top_line_drop,
        )

    def setup_layout(self) -> None:
        self.layout.get("title").set_anchor_default("top-left").set_arrange_gap(0.26)
        self.layout.get("footer").set_anchor_default("bottom-left")
        self._place_regions(wide=False)

    def on_slide_start(self) -> None:
        self._slide_kind = self._next_slide_kind
        self._next_slide_kind = "content"
        self._place_regions(wide=False)

    def _place_regions(self, wide: bool) -> None:
        """Give the ``title`` region the left column and the ``content``
        region the right column, or with ``wide`` the title a strip across
        both columns and the content both columns under it. The ``footer``
        region is the foot of the left column, which the content of a wide
        slide stops above.
        """
        left, content_left, right, top = self._columns()
        bottom = -config.slide_height / 2 + self.margin
        column_width = content_left - self.gutter - left

        def place(name: str, x0: float, x1: float, y0: float, y1: float) -> None:
            self.layout.get(name).set_width(x1 - x0).set_height(y1 - y0).set_center(
                ((x0 + x1) / 2, (y0 + y1) / 2)
            )

        footer_top = bottom + self.footer_height
        place("footer", left, left + column_width, bottom, footer_top)
        if wide:
            title_bottom = top - self.wide_title_height
            place("title", left, right, title_bottom, top)
            place("content", left, right, footer_top, title_bottom)
        else:
            place("title", left, left + column_width, footer_top, top)
            place("content", content_left, right, bottom, top)

    def wide(self) -> None:
        """Set this slide's title on top and give its content both columns."""
        self.check_first_line("wide")
        self._place_regions(wide=True)
        self.rebuild_title()

    # --- Directives ---------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Open a section page on ``section:``, then run the base directive
        handling.
        """
        section = directive.get("section")
        if section is not None:
            self._section_count += 1
            self._open_section_page(str(section))
        super().on_directive(directive)

    def _open_section_page(self, name: str) -> None:
        """Build an uncounted page: the section number at the top of the left
        column and ``name`` at the top of the right column.
        """
        left, content_left, right, top = self._columns()
        self._next_slide_kind = "section"
        self.new_slide(counted=False)
        font = config.get("title.font")
        number = Text(
            str(self._section_count),
            font=font,
            fontsize=44,
            weight=300,
            fill_color="raster.accent",
            pos=(left, top),
            anchor="top-left",
        )
        title = Text(
            name,
            font=font,
            fontsize=22,
            weight=700,
            fill_color="raster.ink",
            max_width=right - content_left,
            line_gap=0.3,
            pos=(content_left, top),
            anchor="top-left",
        )
        self.current_slide.add(Group(children=[number, title]))
        self.end_slide()

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return a copy of the backdrop of the current kind of slide."""
        kind = "cover" if self.current_slide.is_cover else self._slide_kind
        return self._backdrop(kind).copy()

    @functools.cache
    def _backdrop(self, kind: str) -> Group:
        """Return a slide backdrop: paper, plus a hairline across the top
        margin of a content slide.
        """
        W, H = config.slide_width, config.slide_height
        group = Group(anchor="top-left")
        group.add(Rectangle(W, H, fill_color="raster.paper"))
        if kind == "content":
            y = H / 2 - self.margin
            group.add(
                Line(
                    (-W / 2 + self.margin, y),
                    (W / 2 - self.margin, y),
                    stroke_color="raster.ink",
                    stroke_width=self.hairline_width,
                )
            )
        return group

    # --- Cover --------------------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the dates at the top of the left column, the
        authors at its foot, the title and subtitle in the right column, and
        the logos. A list for ``subtitle``, ``author`` or ``date`` sets one
        line per item.
        """
        left, content_left, right, top = self._columns()
        bottom = -config.slide_height / 2 + self.margin
        column_width = content_left - self.gutter - left
        content_width = right - content_left

        def lines(key: str, role: str, max_width: float) -> list[Text]:
            value = props.get(key)
            if not value:
                return []
            return [
                Text(
                    item,
                    font=config.get(f"{role}.font"),
                    fontsize=config.get(f"{role}.fontsize"),
                    weight=config.get(f"{role}.fontweight"),
                    fill_color=config.get(f"{role}.color"),
                    max_width=max_width,
                    line_gap=0.17,
                )
                for item in ([value] if isinstance(value, str) else value)
            ]

        title_text = Text(
            title,
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            max_width=content_width,
            line_gap=0.32,
        )
        subtitles = lines("subtitle", "cover.subtitle", content_width)
        heading = [title_text, *subtitles]
        gaps = [0.6] + [0.25] * (len(subtitles) - 1) if subtitles else []
        self.fit_text_height(heading, top - bottom - 1.5 - sum(gaps))
        y = top
        for text, gap in zip(heading, [0.0, *gaps]):
            y -= gap
            text.set_anchor("top-left")
            text.move_to((content_left, y))
            y -= text.get_height()

        dates = lines("date", "cover.author", column_width)
        if dates:
            arrange(dates, pos=(left, top), anchor="top-left", gap=0.2)
        authors = lines("author", "cover.author", column_width)
        if authors:
            arrange(authors, pos=(left, bottom), anchor="bottom-left", gap=0.2)

        elements = [*heading, *dates, *authors]
        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices((content_left, top), (right, bottom))
            elements += self.cover_logos(logos, frame)

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    # --- Content title ------------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title and its subtitle under it, both
        wrapped at the width of the ``title`` region.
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
                line_gap=0.2,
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
                line_gap=0.17,
            )
            title_region.add(subtitle)
            members.add(subtitle)

        slide.add(members)
        return members

    # --- Footer -------------------------------------------------------------
    def add_footer(self, show_total: bool = False) -> Group:
        """Build the footer: the page number at the foot of the left column."""
        members = super().add_footer(show_total)
        for number in members.children:
            number.set_anchor("bottom-left")
            number.move_to(self.layout.get("footer").get_anchor_point("bottom-left"))
        return members

    # --- Tables -------------------------------------------------------------
    def add_table(
        self,
        rows: list | str,
        options: str = "",
        region: str = "active",
        **table_kwargs,
    ) -> Table:
        """Create a :class:`RasterTable` and add it to a region and the
        slide.
        """
        target_region, kwargs = self.resolve_table_options(
            options, region, table_kwargs, RasterTable
        )
        el = RasterTable(rows, **kwargs)
        el.indent = self.content_indent
        self.current_slide.add(el)
        target_region.add(el)
        return el
