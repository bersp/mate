"""Airy template: White page, light serif type and red details.

Large light serif titles under a running head (the running section on the
left, the slide number on the right), an accent rule running in from the left
edge beside the first line of every title, generous margins and one accent
colour. Bullets and list numbers take the accent, and tables carry horizontal
rules only, with an italic header.
Colours: re-tinted palette + ``airy.*`` (accent, hairline).
Config: ``airy.caption.fontsize``, ``airy.source.fontsize`` and
``airy.section.fontsize`` size the caption, the source line and the section
heading.
Fonts: Spectral, New Computer Modern Math.
Directives: ``section`` (with an optional ``subtitle``) opens an uncounted
section slide and sets the running section; the cover takes ``affiliation``
(one per author) beside ``author``.
Commands: ``caption`` adds a figure caption; ``source`` adds a source line at
the foot of the slide.
Defines: ``background``, ``add_cover``, ``add_title``, ``add_footer``,
``add_heading``, ``add_bullet_item``, ``add_table``.
"""

from __future__ import annotations

import functools
from itertools import zip_longest

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.directive import Directive
from ..core.element import Element, measure_all
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.shapes import Rectangle
from ..elements.spacing import VSpace
from ..elements.table import Table
from ..elements.text import Text


class AiryTable(Table):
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
    margin = 1.2  # left and right page margin
    head_drop = 0.45  # running head centre below the top edge
    section_top = 1.2  # top of a section heading
    fonts = ["Spectral"]
    directive_properties = {
        "section": "open a section slide, with an optional subtitle, and name it "
        "in the running head of every later slide",
        "affiliation": "the affiliation line of the cover, one per author",
    }

    commands = {
        "caption": "a figure caption, aligned as images are",
        "source": "a source line at the bottom-left of the slide",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#1E1D1B",
                "darkest_gray": "#2C2A27",
                "darker_gray": "#45423D",
                "dark_gray": "#625E57",
                "gray": "#A39E95",
                "lighter_gray": "#DAD6CF",
                "lightest_gray": "#EEEBE6",
                "white": "#FFFFFF",
                "red": "#B5473A",
                "orange": "#C7793F",
                "yellow": "#C9A13B",
                "green": "#5B8456",
                "aqua": "#4E8C8A",
                "blue": "#3F6491",
                "purple": "#7A5A8E",
                "airy.accent": "#B03A2E",
                "airy.hairline": "#DAD6CF",
            }
        )

        serif = "Spectral"
        config.set_multiple(
            {
                "region.full_with_margins.margins": self.margin,
                "region.content.arrange_gap": 0.3,
                "text.font": serif,
                "text.fontsize": 10.5,
                "text.line_gap": 0.17,
                "title.font": serif,
                "title.fontweight": 300,
                "title.fontsize": 20.0,
                "subtitle.font": serif,
                "subtitle.fontweight": 300,
                "subtitle.fontsize": 12.0,
                "subtitle.color": "airy.accent",
                "h3.font": serif,
                "h3.fontweight": 600,
                "h3.fontsize": 11.0,
                "h4.font": serif,
                "h4.fontweight": 600,
                "h4.fontsize": 10.5,
                "h5.font": serif,
                "h5.fontweight": 600,
                "h5.fontsize": 10.0,
                "h6.font": serif,
                "h6.fontweight": 600,
                "h6.fontsize": 10.0,
                "h6.color": "dark_gray",
                "cover.title.font": serif,
                "cover.title.fontweight": 300,
                "cover.title.fontsize": 30.0,
                "cover.subtitle.font": serif,
                "cover.subtitle.fontweight": 300,
                "cover.subtitle.fontsize": 14.0,
                "cover.subtitle.color": "airy.accent",
                "cover.author.font": serif,
                "cover.author.fontweight": 600,
                "cover.author.fontsize": 10.0,
                "cover.logos.anchor": "top-right",
                "cover.logos.height": 0.7,
                "math.font": "New Computer Modern Math",
                "math.fontsize": 11.0,
                "table.fontsize": 10.0,
                "table.header_fontweight": "regular",
                "table.header_color": "dark_gray",
                "table.rules": "horizontal",
                "table.rule_color": "black",
                "table.outer_rule_width": 0.035,
                "table.inner_rule_width": 0.015,
                "table.padding_x": 0.25,
                "table.padding_y": 0.11,
                "list.bullet.symbols": ["dash", "circle", "dash"],
                "list.bullet.gap": 0.22,
                "footer.font": serif,
                "footer.fontsize": 7.5,
                "footer.color": "dark_gray",
                "airy.caption.fontsize": 8.0,
                "airy.source.fontsize": 6.5,
                "airy.section.fontsize": 30.0,
            }
        )

        self._section: str | None = None
        self._is_section_slide = False
        self._edge_rule_text: Text | None = None
        self._title_cap_heights: dict[tuple, float] = {}

    def setup_layout(self) -> None:
        inset = self.margin - 0.7
        self.layout.get("title").adjust_borders(
            left=-inset, right=-inset, top=-1.3, bottom=0.55
        ).set_anchor_default("top-left").set_arrange_gap(0.3)
        self.layout.get("content").adjust_borders(
            left=-inset, right=-inset, top=-0.85, bottom=-0.2
        )
        self.layout.get("footer").adjust_borders(left=-inset, right=-inset)
        self.layout.get("left_margin").adjust_borders(right=inset)
        self.layout.get("right_margin").adjust_borders(left=inset)

    # --- Slide hooks --------------------------------------------------------
    def on_slide_start(self) -> None:
        """Clear the slide kind and the text the edge rule follows."""
        self._is_section_slide = False
        self._edge_rule_text = None

    def on_slide_arranged(self) -> None:
        """Add the edge rule beside the first line of the slide's title, cover
        title or section heading.
        """
        text = self._edge_rule_text
        if text is None:
            return
        cap = self._title_cap_height(
            text.get_font(), text.get_fontsize(), text.get_weight()
        )
        top = text.get_anchor_point("top-left").y
        self.current_slide.add(self._edge_rule(top - cap / 2))

    # --- Directives and commands --------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Open a section slide on ``section:``, which also sets the running
        section, then run the base directive handling.
        """
        section = directive.get("section")
        if section is not None:
            self._section = str(section)
            self.new_slide(counted=False)
            self._is_section_slide = True
            self._add_section_heading(self._section, directive.get("subtitle"))
            self.end_slide()
        super().on_directive(directive)

    def _add_section_heading(
        self, section: str, subtitle: str | list[str] | None
    ) -> Group:
        """Add the section slide's heading: the section, light and large in the
        accent colour, with one line per ``subtitle`` item under it.
        """
        W = config.slide_width
        width = W - 2 * self.margin - 2.0
        heading = Text(
            section,
            font=config.get("title.font"),
            fontsize=config.get("airy.section.fontsize"),
            weight=config.get("title.fontweight"),
            fill_color="airy.accent",
            max_width=width,
            line_gap=0.4,
        )
        subtitle = subtitle or []
        lines = [
            Text(
                str(line),
                font=config.get("subtitle.font"),
                fontsize=config.get("subtitle.fontsize"),
                weight=config.get("subtitle.fontweight"),
                style="italic",
                fill_color=config.get("subtitle.color"),
                max_width=width,
            )
            for line in ([subtitle] if isinstance(subtitle, str) else subtitle)
        ]
        heading_gap, line_gap = 0.35, 0.15
        room = (
            self.section_top
            + config.slide_height / 2
            - 1.2
            - (heading_gap + line_gap * (len(lines) - 1) if lines else 0.0)
        )
        self.fit_text_height([heading, *lines], room)
        stack: list[Element] = [heading]
        for index, line in enumerate(lines):
            stack += [VSpace(line_gap if index else heading_gap), line]
        arrange(stack, pos=(-W / 2 + self.margin, self.section_top), anchor="top-left")
        self._edge_rule_text = heading
        members = Group(children=stack)
        self.current_slide.add(members)
        return members

    # --- Background ---------------------------------------------------------
    def background(self) -> Group | None:
        """Return the running-head hairline on a content slide, nothing on a
        cover or a section slide.
        """
        if self.current_slide.is_cover or self._is_section_slide:
            return None
        return self._running_head_rule()

    @functools.cache
    def _running_head_rule(self) -> Group:
        """Return the hairline under the running head, from margin to margin."""
        W, H = config.slide_width, config.slide_height
        rule = Rectangle(
            W - 2 * self.margin,
            0.012,
            fill_color="airy.hairline",
            pos=(0.0, H / 2 - self.head_drop - 0.2),
        )
        return Group([rule])

    # --- Decoration helpers -------------------------------------------------
    def _edge_rule(self, y: float) -> Rectangle:
        """Return the accent rule running from the left edge of the slide to
        just short of the text column, at height ``y``.
        """
        W = config.slide_width
        length = self.margin - 0.35
        return Rectangle(
            length,
            0.04,
            fill_color="airy.accent",
            pos=(-W / 2 + length / 2, y),
        )

    def _title_cap_height(self, font: str, fontsize: float, weight) -> float:
        """Return the height of ``"A"`` in a title face, measured once per face."""
        key = (font, fontsize, weight)
        height = self._title_cap_heights.get(key)
        if height is None:
            probe = Text("A", font=font, fontsize=fontsize, weight=weight)
            measure_all([probe])
            height = probe.get_height()
            self._title_cap_heights[key] = height
        return height

    # --- Cover --------------------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the date in the running-head row, the title and
        one line per subtitle with the edge rule, and the author block under
        a hairline, one column per author with the affiliation below the
        name.
        """
        W, H = config.slide_width, config.slide_height
        left_x = -W / 2 + self.margin
        text_width = W - 2 * self.margin - 1.5
        elements: list[Element] = []

        date = props.get("date")
        if date:
            elements.append(
                Text(
                    date if isinstance(date, str) else ", ".join(date),
                    font=config.get("footer.font"),
                    fontsize=config.get("footer.fontsize"),
                    weight=config.get("footer.fontweight"),
                    fill_color="airy.accent",
                    letter_spacing=0.12,
                    case="upper",
                    pos=(left_x, H / 2 - self.head_drop),
                    anchor="center-left",
                )
            )

        title_el = Text(
            title,
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            max_width=text_width,
            line_gap=0.35,
        )
        subtitle = props.get("subtitle") or []
        subtitles = [
            Text(
                line,
                font=config.get("cover.subtitle.font"),
                fontsize=config.get("cover.subtitle.fontsize"),
                weight=config.get("cover.subtitle.fontweight"),
                style="italic",
                fill_color=config.get("cover.subtitle.color"),
                max_width=text_width,
            )
            for line in ([subtitle] if isinstance(subtitle, str) else subtitle)
        ]
        title_gap, subtitle_gap, stack_bottom = 0.45, 0.15, -0.35
        room = (
            H / 2
            - self.head_drop
            - 0.7
            - stack_bottom
            - (title_gap + subtitle_gap * (len(subtitles) - 1) if subtitles else 0.0)
        )
        self.fit_text_height([title_el, *subtitles], room)
        stack: list[Element] = [title_el]
        for index, line in enumerate(subtitles):
            stack += [VSpace(subtitle_gap if index else title_gap), line]
        arrange(stack, pos=(left_x, stack_bottom), anchor="bottom-left")
        elements += stack
        self._edge_rule_text = title_el

        authors = props.get("author")
        affiliations = props.get("affiliation")
        if authors or affiliations:
            elements += self._author_block(authors, affiliations)

        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices(
                (left_x, H / 2 - self.head_drop + 0.2), (-left_x, -H / 2 + 0.6)
            )
            elements += self.cover_logos(logos, frame)

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    def _author_block(
        self, authors: str | list[str] | None, affiliations: str | list[str] | None
    ) -> list[Element]:
        """Return the cover's author columns under a hairline, each a name over
        its affiliation.
        """
        W, H = config.slide_width, config.slide_height
        left_x = -W / 2 + self.margin
        authors = [authors] if isinstance(authors, str) else authors or []
        affiliations = (
            [affiliations] if isinstance(affiliations, str) else affiliations or []
        )
        columns = list(zip_longest(authors, affiliations))
        column_width = (W - 2 * self.margin) / max(len(columns), 3)
        top_y = -H / 2 + 2.0

        elements: list[Element] = [
            Rectangle(
                W - 2 * self.margin,
                0.012,
                fill_color="airy.hairline",
                pos=(0.0, top_y + 0.45),
            )
        ]
        for index, (name, affiliation) in enumerate(columns):
            column = []
            if name:
                column.append(
                    Text(
                        name,
                        font=config.get("cover.author.font"),
                        fontsize=config.get("cover.author.fontsize"),
                        weight=config.get("cover.author.fontweight"),
                        fill_color=config.get("cover.author.color"),
                        max_width=column_width - 0.4,
                    )
                )
            if affiliation:
                column.append(
                    Text(
                        affiliation,
                        font=config.get("cover.author.font"),
                        fontsize=config.get("cover.author.fontsize") * 0.85,
                        weight="regular",
                        style="italic",
                        fill_color="dark_gray",
                        max_width=column_width - 0.4,
                        line_gap=0.12,
                    )
                )
            arrange(
                column,
                pos=(left_x + index * column_width, top_y),
                anchor="top-left",
                gap=0.2,
            )
            elements += column
        return elements

    # --- Content slide ------------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title: light and large, with the subtitle
        in accent italics below it.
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
                line_gap=0.28,
            )
            title_region.add(title)
            members.add(title)
            self._edge_rule_text = title

        if slide.subtitle is not None:
            subtitle_width = config.get("subtitle.max_width")
            if subtitle_width is None:
                subtitle_width = title_region.width
            subtitle = Text(
                slide.subtitle,
                font=config.get("subtitle.font"),
                fontsize=config.get("subtitle.fontsize"),
                weight=config.get("subtitle.fontweight"),
                style="italic",
                fill_color=config.get("subtitle.color"),
                max_width=subtitle_width,
            )
            title_region.add(subtitle)
            members.add(subtitle)

        slide.add(members)
        return members

    def add_footer(self, show_total: bool = False) -> Group:
        """Build the running head: the running section on the left, in accent
        small capitals, and the slide number on the right.
        """
        members = Group()
        W, H = config.slide_width, config.slide_height
        head_y = H / 2 - self.head_drop
        number = self.current_slide.number
        if show_total and self.total_slides is None:
            raise ValueError(
                "add_footer(show_total=True) needs a declared total in the presentation"
            )
        label = f"{number} / {self.total_slides}" if show_total else str(number)
        style = {
            "font": config.get("footer.font"),
            "fontsize": config.get("footer.fontsize"),
            "weight": config.get("footer.fontweight"),
        }

        members.add(
            Text(
                label,
                fill_color=config.get("footer.color"),
                pos=(W / 2 - self.margin, head_y),
                anchor="center-right",
                **style,
            )
        )
        if self._section:
            members.add(
                Text(
                    self._section,
                    fill_color="airy.accent",
                    letter_spacing=0.12,
                    case="upper",
                    pos=(-W / 2 + self.margin, head_y),
                    anchor="center-left",
                    **style,
                )
            )
        return members

    # --- Body text ----------------------------------------------------------
    def add_heading(self, level: int, text: str) -> Text:
        """Render an in-body heading, with extra room above it when content
        precedes it in the region.
        """
        target_region = self.resolve_region("active")
        if target_region.elements:
            self.add_vspace(target_region.arrange_gap + 0.2)
        return super().add_heading(level, text)

    def add_bullet_item(
        self, text: str, *, color: str | None = None, **item_kwargs
    ) -> Group:
        """Add one bullet item whose marker is drawn in the accent colour."""
        return super().add_bullet_item(
            text, color="airy.accent" if color is None else color, **item_kwargs
        )

    # --- Content commands ---------------------------------------------------
    def caption(
        self, text: str, region: str = "active", *, label: str | None = None
    ) -> Text:
        """Add a figure caption in the caption size, aligned as images are.

        ``label`` (``"Figure 2"``) opens the caption in the accent colour.
        """
        if label is not None:
            text = f'[{label}.][color="airy.accent", weight=600] {text}'
        target_region = self.resolve_region(region)
        return self.add_text(
            text,
            region=region,
            align=config.get("image.align"),
            fontsize=config.get("airy.caption.fontsize"),
            fill_color="dark_gray",
            max_width=(target_region.width - self.content_indent) * 0.85,
            line_gap=0.12,
        )

    def source(self, text: str) -> Text:
        """Add a source line in footnote size at the bottom-left of the slide."""
        footer_region = self.layout.get("footer")
        el = Text(
            text,
            font=config.get("text.font"),
            fontsize=config.get("airy.source.fontsize"),
            style="italic",
            fill_color="dark_gray",
            max_width=footer_region.width - 1.0,
            pos=footer_region.get_anchor_point("center-left"),
            anchor="center-left",
        )
        self.current_slide.add(el)
        return el

    def add_table(
        self,
        rows: list | str,
        options: str = "",
        region: str = "active",
        **table_kwargs,
    ) -> Table:
        """Create an :class:`AiryTable` and add it to a region and the slide.

        ``rows`` is a list of rows or the text of a Markdown pipe table;
        ``options`` is a table fence's verbatim property text; see
        :meth:`resolve_table_options`.
        """
        target_region, kwargs = self.resolve_table_options(
            options, region, table_kwargs, AiryTable
        )
        el = AiryTable(rows, **kwargs)
        el.indent = self.content_indent
        self.current_slide.add(el)
        target_region.add(el)
        return el
