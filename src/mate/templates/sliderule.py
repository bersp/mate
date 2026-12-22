"""Sliderule template: Dark blue page with a ruler at the bottom that marks progress.

Every content slide carries a graduated scale along the bottom, across the
text width: a brass index mark on it shows the slide's position in the deck,
with the slide number under the mark. The cover carries a large graduated
circle entering from the right edge. A ``section:`` directive opens an
uncounted section page: a roman numeral over the section name.
Colours: full palette + ``sliderule.*`` (ground, ink, dim, scale, brass). The
shared names are tinted for the dark ground: ``black`` is the ink and
``white`` the ground.
Fonts: Gentium Book Plus, Libertinus Math for the equations.
Footer: the index mark of the scale and the slide number.
Defines: ``background``, ``add_cover``, ``add_title``, ``add_footer``,
``add_table``, ``on_directive``.
"""

from __future__ import annotations

import functools
import math

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.directive import Directive
from ..core.drawable import Drawable
from ..core.element import Element
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.shapes import Arc, Curve, LineTo, MoveTo, Polygon, Rectangle
from ..elements.table import Table
from ..elements.text import Text


def _bullet_dim_dash(size: float, color: str) -> Drawable:
    """Return a dash in the dim colour, whatever the colour of the text."""
    return Rectangle(
        size, config.get("list.bullet.dash_thickness"), fill_color="sliderule.dim"
    )


def _roman_numeral(number: int) -> str:
    """Return ``number`` (1 or more) in roman numerals."""
    numeral = ""
    for value, symbol in (
        (1000, "M"),
        (900, "CM"),
        (500, "D"),
        (400, "CD"),
        (100, "C"),
        (90, "XC"),
        (50, "L"),
        (40, "XL"),
        (10, "X"),
        (9, "IX"),
        (5, "V"),
        (4, "IV"),
        (1, "I"),
    ):
        count, number = divmod(number, value)
        numeral += symbol * count
    return numeral


class MeridianTable(Table):
    """A :class:`Table` whose header row is set in italics.

    Parameters
    ----------
    rows, column_align, widths, ...
        See :class:`~mate.elements.table.Table`.
    """

    def build_cells(self) -> list[Element]:
        if self.header:
            for cell in self.cells[0]:
                if cell is not None:
                    cell.set_style("italic")
        return super().build_cells()


class PresentationTemplate(PresentationTemplateBase):
    margin = 1.5  # left and right margin of every slide
    title_top = 0.8  # top of the title below the top edge
    title_height = 1.5  # room of the title and the subtitle
    scale_y = 0.72  # base line of the scale above the bottom edge
    scale_divisions = 120
    tick_heights = (0.07, 0.12, 0.19)  # a division, every fifth, every tenth
    hairline = 0.012  # stroke width of the scale and the cover's circle
    fonts = ["Gentium Book Plus"]
    directive_properties = {
        "section": "open a section page: a roman numeral over the section name",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#e8e2d0",
                "darkest_gray": "#d0ccbf",
                "darker_gray": "#b1b3b1",
                "dark_gray": "#8c96a8",
                "gray": "#6c778b",
                "lighter_gray": "#3d485b",
                "lightest_gray": "#1c2432",
                "white": "#0f1520",
                "red": "#d68f7e",
                "orange": "#d6a274",
                "yellow": "#cfae63",
                "green": "#9db58c",
                "aqua": "#8dbab4",
                "blue": "#93abd0",
                "purple": "#b49dcc",
                "sliderule.ground": "#0f1520",
                "sliderule.ink": "#e8e2d0",
                "sliderule.dim": "#8c96a8",
                "sliderule.scale": "#5d6a80",
                "sliderule.brass": "#cfae63",
            }
        )

        font = "Gentium Book Plus"
        config.set_multiple(
            {
                "text.font": font,
                "text.fontsize": 11.5,
                "text.line_gap": 0.24,
                "region.content.arrange_gap": 0.34,
                "title.font": font,
                "title.fontweight": "regular",
                "title.fontsize": 17.0,
                "title.fit_min_scale": 0.85,
                "subtitle.font": font,
                "subtitle.fontsize": 11.5,
                "subtitle.color": "sliderule.dim",
                **{f"h{level}.font": font for level in range(3, 7)},
                "cover.title.font": font,
                "cover.title.fontweight": "regular",
                "cover.title.fontsize": 30.0,
                "cover.subtitle.font": font,
                "cover.subtitle.fontsize": 14.0,
                "cover.author.font": font,
                "cover.author.fontsize": 10.0,
                "cover.author.color": "sliderule.dim",
                "math.fontsize": 11.5,
                "typst.preamble": (
                    '#show math.equation: set text(font: "Libertinus Math")'
                ),
                "table.fontsize": 10.0,
                "table.padding_x": 0.25,
                "table.header_fontweight": "regular",
                "table.rule_color": "sliderule.scale",
                "table.outer_rule_width": 0.02,
                "table.inner_rule_width": 0.012,
                "list.bullet.symbols": ["dim_dash"],
                "list.bullet.scale": 0.6,
                "list.bullet.dash_thickness": 0.025,
                "list.bullet.gap": 0.22,
                "footer.font": font,
                "footer.fontsize": 7.5,
                "footer.color": "sliderule.dim",
            }
        )
        self.bullet_symbols["dim_dash"] = _bullet_dim_dash

        self._section_count = 0

    def setup_layout(self) -> None:
        W, H = config.slide_width, config.slide_height
        inner_width = W - 2 * self.margin
        title_top = H / 2 - self.title_top
        self.layout.get("title").set_width(inner_width).set_height(
            self.title_height
        ).set_center((0, title_top - self.title_height / 2)).set_anchor_default(
            "top-left"
        ).set_arrange_gap(0.22)

        content_top = title_top - self.title_height
        content_bottom = -H / 2 + self.scale_y + 0.6
        self.layout.get("content").set_width(inner_width).set_height(
            content_top - content_bottom
        ).set_center((0, (content_top + content_bottom) / 2))

    # --- Directives -------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Open a section page on ``section:``, then run the base directive
        handling.
        """
        section = directive.get("section")
        if section is not None:
            self._section_count += 1
            self._add_section_page(str(section))
        super().on_directive(directive)

    def _add_section_page(self, name: str) -> None:
        """Build an uncounted page holding the section's roman numeral over
        its name.
        """
        W = config.slide_width
        font = config.get("title.font")
        numeral = Text(
            _roman_numeral(self._section_count),
            font=font,
            fontsize=12,
            fill_color="sliderule.brass",
        )
        section_name = Text(
            name,
            font=font,
            fontsize=26,
            style="italic",
            fill_color=config.get("title.color"),
            max_width=W - 2 * self.margin,
            line_gap=0.3,
        )
        self.new_slide(counted=False)
        arrange(
            [numeral, section_name],
            pos=(-W / 2 + self.margin, 0.5),
            anchor="center-left",
            gap=0.4,
        )
        self.current_slide.add(Group(children=[numeral, section_name]))
        self.end_slide()

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return a copy of the backdrop of the current kind of slide."""
        return self._backdrop(self.current_slide.is_cover).copy()

    @functools.cache
    def _backdrop(self, is_cover: bool) -> Group:
        """Return a slide backdrop: the ground, under the graduated circle on
        a cover and under the scale on any other slide.
        """
        W, H = config.slide_width, config.slide_height
        group = Group(anchor="top-left")
        group.add(Rectangle(W, H, fill_color="sliderule.ground"))
        for element in self._circle() if is_cover else [self._scale()]:
            group.add(element)
        return group

    def _tick_height(self, division: int) -> float:
        """Return the height of the tick of a division: every tenth is the
        tallest, every fifth stands between it and the others.
        """
        short, fifth, tenth = self.tick_heights
        if division % 10 == 0:
            return tenth
        return fifth if division % 5 == 0 else short

    def _scale(self) -> Curve:
        """Return the scale of a slide: a base line across the text width with
        one tick per division.
        """
        W, H = config.slide_width, config.slide_height
        left = -W / 2 + self.margin
        width = W - 2 * self.margin
        base_y = -H / 2 + self.scale_y

        segments = [MoveTo((left, base_y)), LineTo((left + width, base_y))]
        for division in range(self.scale_divisions + 1):
            x = left + width * division / self.scale_divisions
            segments.append(MoveTo((x, base_y)))
            segments.append(LineTo((x, base_y + self._tick_height(division))))
        return Curve(
            segments, stroke_color="sliderule.scale", stroke_width=self.hairline
        )

    def _circle(self) -> list[Curve]:
        """Return the cover's graduated circle: two concentric arcs entering
        from the right edge, with one tick per degree between them.
        """
        W = config.slide_width
        center = (W / 2 + 2.6, -0.4)
        radius = 7.4
        limb = 1.5 * self.tick_heights[2]
        start_angle, sweep_angle = 125, 110

        segments = []
        for degree in range(start_angle, start_angle + sweep_angle + 1):
            angle = math.radians(degree)
            direction = (math.cos(angle), math.sin(angle))
            inner = radius - 1.5 * self._tick_height(degree)
            segments.append(
                MoveTo(
                    (
                        center[0] + radius * direction[0],
                        center[1] + radius * direction[1],
                    )
                )
            )
            segments.append(
                LineTo(
                    (center[0] + inner * direction[0], center[1] + inner * direction[1])
                )
            )
        style = {"stroke_color": "sliderule.scale", "stroke_width": self.hairline}
        return [
            Arc(radius, start_angle, sweep_angle, circle_center=center, **style),
            Arc(radius - limb, start_angle, sweep_angle, circle_center=center, **style),
            Curve(segments, **style),
        ]

    # --- Cover --------------------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the title in italics over the subtitle, the author
        and the date at the bottom left, and the logos. A list for
        ``subtitle``, ``author`` or ``date`` sets one line per item.
        """
        W, H = config.slide_width, config.slide_height
        left = -W / 2 + self.margin
        text_width = W * 0.56

        def lines(key: str, role: str) -> list[Text]:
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
                    max_width=text_width,
                )
                for item in ([value] if isinstance(value, str) else value)
            ]

        title_text = Text(
            title,
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            style="italic",
            fill_color=config.get("cover.title.color"),
            max_width=text_width,
            line_gap=0.2,
        )
        heading = [title_text, *lines("subtitle", "cover.subtitle")]
        arrange(heading, pos=(left, 0.9), anchor="center-left", gap=0.55)

        credits = lines("author", "cover.author") + lines("date", "cover.author")
        if credits:
            arrange(
                credits,
                pos=(left, -H / 2 + self.scale_y),
                anchor="bottom-left",
                gap=0.18,
            )

        elements = [*heading, *credits]
        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices((left, H / 2 - 0.9), (-left, -H / 2 + 0.9))
            elements += self.cover_logos(logos, frame)

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    # --- Content title ------------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title in italics, over its subtitle."""
        members = super().add_title()
        title = self.current_slide.title_text
        if title is not None:
            title.set_style("italic")
        return members

    # --- Footer -------------------------------------------------------------
    def add_footer(self, show_total: bool = False) -> Group:
        """Build the footer: the index mark above the scale at the slide's
        share of the deck, and the slide number under it. With no declared
        total the number sits under the right end of the scale and the mark is
        left out.
        """
        W, H = config.slide_width, config.slide_height
        width = W - 2 * self.margin
        base_y = -H / 2 + self.scale_y
        number = self.current_slide.number

        members = Group()
        if self.total_slides:
            x = -W / 2 + self.margin + width * min(number / self.total_slides, 1.0)
            tip_y = base_y + self.tick_heights[2] + 0.05
            members.add(
                Polygon(
                    [(x, tip_y), (x - 0.07, tip_y + 0.13), (x + 0.07, tip_y + 0.13)],
                    fill_color="sliderule.brass",
                )
            )
        else:
            x = W / 2 - self.margin
        members.add(
            Text(
                f"{number}/{self.total_slides}" if show_total else str(number),
                font=config.get("footer.font"),
                fontsize=config.get("footer.fontsize"),
                weight=config.get("footer.fontweight"),
                fill_color=config.get("footer.color"),
                pos=(x, base_y - 0.14),
                anchor="top-center" if self.total_slides else "top-right",
            )
        )
        return members

    # --- Tables -------------------------------------------------------------
    def add_table(
        self,
        rows: list | str,
        options: str = "",
        region: str = "active",
        **table_kwargs,
    ) -> Table:
        """Create a :class:`MeridianTable` and add it to a region and the slide.

        ``rows`` is a list of rows or the text of a Markdown pipe table;
        ``options`` is a table fence's verbatim property text; see
        :meth:`resolve_table_options`.
        """
        target_region, kwargs = self.resolve_table_options(
            options, region, table_kwargs, MeridianTable
        )
        el = MeridianTable(rows, **kwargs)
        el.indent = self.content_indent
        self.current_slide.add(el)
        target_region.add(el)
        return el
