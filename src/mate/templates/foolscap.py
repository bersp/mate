"""Foolscap template: Pale page, thin lines and a dark red band.

A pale page crossed by two hairlines set near its edges, running past them,
and a deep band that is a strip on the cover and on content slides and a
large block on section and numbers slides.
Directives: ``contents:`` (a list, under ``title:``) opens a contents slide,
``section:`` (with ``subtitle:`` as its lead) a numbered section slide and the
running section of the footer, ``numbers:`` (a list of (number, label) pairs)
a numbers slide; each opens an uncounted slide of its own.
Commands: ``> stat : "92%", "label"`` sets a figure over its label.
Colours: full palette + ``foolscap.*`` (paper, ink, rule_on_ink).
Config: ``foolscap.numeral.font`` sets the serif of the numerals and
``foolscap.section.label`` the word beside a section number; the ``table.*``
keys carry the ink rules.
Fonts: Young Serif for titles and numerals, Atkinson Hyperlegible for the rest.
Footer: the running section beside the mark, the page number on the right.
Defines: ``background``, ``add_cover``, ``add_footer``, ``add_heading``,
``on_directive``, ``stat``.
"""

from __future__ import annotations

import functools
import math

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.directive import Directive
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.shapes import Circle, Line, Rectangle
from ..elements.spacing import VSpace
from ..elements.text import Text


def _lines(value: str | list | None) -> list[str]:
    """Return a cover or directive value as its list of lines: none, the one
    string, or one line per item of a list.
    """
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value]
    return [str(value)]


class PresentationTemplate(PresentationTemplateBase):
    frame_inset = 0.6  # distance of a frame hairline from its slide edge
    hairline_width = 0.018
    strip_width = 0.3  # deep strip down the right edge of a content slide
    cover_band_height = 0.85
    cover_rule_y = -1.0  # height of the cover's horizontal hairline
    contents_block_width = 1.3
    section_block_top = 1.9
    numbers_block_top = 0.3
    mark_radius = 0.15
    heading_space = 0.5  # space above an in-body heading that follows a block
    cover_subtitle_space = 0.5  # space between the cover title and its subtitle
    footer_section_length = 44  # characters of the running section the footer prints
    fonts = ["Atkinson Hyperlegible", "Young Serif"]
    directive_properties = {
        "contents": "a contents slide: one numbered entry per item, under 'title:'",
        "section": (
            "a numbered section slide, with 'subtitle:' as its lead line; the "
            "section then runs in the footer of every later slide"
        ),
        "numbers": (
            "a numbers slide: a list of (number, label) pairs, the first set on "
            "the page and up to three more in a row on the deep block"
        ),
    }

    commands = {
        "stat": "a figure set large over its label",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#262a2c",
                "darkest_gray": "#2f3437",
                "darker_gray": "#3d4447",
                "dark_gray": "#59625f",
                "gray": "#a2aba9",
                "lighter_gray": "#d2d9d7",
                "lightest_gray": "#dee4e2",
                "white": "#f3f5f4",
                "red": "#a8434f",
                "orange": "#bf7a4e",
                "yellow": "#c4a55e",
                "green": "#5f8a6b",
                "aqua": "#5a9295",
                "blue": "#5e7896",
                "purple": "#8c6584",
                "foolscap.paper": "#e8ecea",
                "foolscap.ink": "#5a1f2e",
                "foolscap.rule_on_ink": "#b48a94",
            }
        )

        serif = "Young Serif"
        sans = "Atkinson Hyperlegible"
        config.set_multiple(
            {
                "foolscap.numeral.font": serif,
                "foolscap.section.label": "Section",
                "text.font": sans,
                "text.fontsize": 11.0,
                "text.line_gap": 0.17,
                "title.font": serif,
                "title.fontweight": "regular",
                "title.fontsize": 19.0,
                "title.color": "foolscap.ink",
                "subtitle.font": sans,
                "subtitle.fontsize": 10.5,
                "subtitle.color": "dark_gray",
                "h3.font": serif,
                "h3.fontweight": "regular",
                "h3.fontsize": 13.0,
                "h3.color": "foolscap.ink",
                "h4.font": sans,
                "h4.fontsize": 11.0,
                "h4.color": "foolscap.ink",
                "h5.font": sans,
                "h5.fontsize": 10.0,
                "h5.color": "dark_gray",
                "h6.font": sans,
                "h6.fontsize": 10.0,
                "h6.color": "dark_gray",
                "cover.title.font": serif,
                "cover.title.fontweight": "regular",
                "cover.title.fontsize": 30.0,
                "cover.title.color": "foolscap.ink",
                "cover.subtitle.font": sans,
                "cover.subtitle.fontsize": 12.0,
                "cover.subtitle.color": "dark_gray",
                "cover.author.font": sans,
                "cover.author.fontsize": 10.0,
                "cover.author.color": "foolscap.ink",
                "math.font": "New Computer Modern Math",
                "math.fontsize": 11.0,
                "table.fontsize": 10.0,
                "table.header_color": "foolscap.ink",
                "table.rules": "horizontal",
                "table.rule_color": "foolscap.ink",
                "table.outer_rule_width": 0.03,
                "table.inner_rule_width": 0.012,
                "table.padding_y": 0.16,
                "list.bullet.symbols": ["dash", "square", "dash"],
                "footer.font": sans,
                "footer.fontweight": "bold",
                "footer.fontsize": 7.5,
                "footer.color": "foolscap.ink",
            }
        )

        self._slide_kind = "content"
        self._section: str | None = None
        self._section_number = 0

    def setup_layout(self) -> None:
        # Clear the left hairline and the right strip, open a gap under the
        # title, part paragraphs wider than their lines, and deepen the footer
        # row to hold the mark.
        self.layout.get("title").adjust_borders(
            left=-0.5, right=-0.45, top=-0.9, bottom=0.15
        ).set_arrange_gap(0.3)
        self.layout.get("content").adjust_borders(
            left=-0.5, right=-0.45, top=-0.5, bottom=-0.25
        ).set_arrange_gap(0.3)
        self.layout.get("footer").adjust_borders(left=-0.5, right=-0.45, top=0.25)

    def add_heading(self, level: int, text: str) -> Text:
        """Render an in-body heading, set apart from the block above it."""
        target_region = self.resolve_region("active")
        if target_region.elements:
            target_region.add(VSpace(self.heading_space))
        return super().add_heading(level, text)

    # --- Directives ---------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Build a contents, section or numbers slide, then run the base
        directive handling.
        """
        contents = directive.get("contents")
        if contents is not None:
            self._contents_slide(directive.get("title", "Contents"), contents)
        section = directive.get("section")
        if section is not None:
            self._section_number += 1
            self._section = str(section)
            self._section_slide(directive.get("subtitle"))
        numbers = directive.get("numbers")
        if numbers is not None:
            self._numbers_slide(numbers)
        super().on_directive(directive)

    def _open_slide(self, kind: str) -> None:
        """Open an uncounted slide drawn on the backdrop of ``kind``."""
        self._slide_kind = kind
        self.new_slide(counted=False)

    def _close_slide(self) -> None:
        """Seal the slide ``_open_slide`` opened."""
        self.end_slide()
        self._slide_kind = "content"

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return the backdrop of the current kind of slide."""
        kind = "cover" if self.current_slide.is_cover else self._slide_kind
        return self._backdrop(kind)

    @functools.cache
    def _backdrop(self, kind: str) -> Group:
        """Return a slide backdrop: the page, the frame hairlines, the deep band
        or block of ``kind``, and the mark.
        """
        W, H = config.slide_width, config.slide_height
        inset = self.frame_inset
        group = Group(anchor="top-left")
        group.add(Rectangle(W, H, fill_color="foolscap.paper"))

        if kind == "cover":
            band_top = -H / 2 + self.cover_band_height
            rule_x = W / 2 - inset - 0.15
            group.add(self._block(-W / 2, W / 2, band_top))
            group.add(
                self._hairline((-W / 2, self.cover_rule_y), (W / 2, self.cover_rule_y))
            )
            group.add(self._hairline((rule_x, H / 2), (rule_x, band_top)))
            group.add(self._hairline((rule_x, band_top), (rule_x, -H / 2), on_ink=True))
            group.add(
                self._mark(
                    (-W / 2 + 1.0, -H / 2 + self.cover_band_height / 2), on_ink=True
                )
            )
        elif kind == "contents":
            block_left = W / 2 - self.contents_block_width
            rule_y = H / 2 - inset + 0.15
            group.add(self._block(block_left, W / 2, H / 2))
            group.add(self._hairline((-W / 2 + inset, H / 2), (-W / 2 + inset, -H / 2)))
            group.add(self._hairline((-W / 2, rule_y), (block_left, rule_y)))
            group.add(
                self._hairline((block_left, rule_y), (W / 2, rule_y), on_ink=True)
            )
            group.add(
                self._mark(
                    (W / 2 - self.contents_block_width / 2, -H / 2 + 0.6), on_ink=True
                )
            )
        elif kind == "section":
            top = self.section_block_top
            rule_x = W / 2 - inset - 0.15
            group.add(self._block(-W / 2, W / 2, top))
            group.add(self._hairline((rule_x, H / 2), (rule_x, top)))
            group.add(self._hairline((rule_x, top), (rule_x, -H / 2), on_ink=True))
            group.add(
                self._hairline(
                    (-W / 2, self.cover_rule_y), (W / 2, self.cover_rule_y), on_ink=True
                )
            )
            group.add(self._mark((-W / 2 + 1.0, -H / 2 + 0.6), on_ink=True))
        elif kind == "numbers":
            top = self.numbers_block_top
            rule_x = -W / 2 + inset
            group.add(self._block(-W / 2, W / 2, top))
            group.add(self._hairline((-W / 2, H / 2 - inset), (W / 2, H / 2 - inset)))
            group.add(self._hairline((rule_x, H / 2), (rule_x, top)))
            group.add(self._hairline((rule_x, top), (rule_x, -H / 2), on_ink=True))
            group.add(self._mark((0.0, -H / 2 + 0.6), on_ink=True))
        else:
            strip_left = W / 2 - self.strip_width
            rule_x = -W / 2 + inset
            rule_y = H / 2 - inset + 0.1
            footer_y = self.layout.get("footer").center.y
            group.add(self._block(strip_left, W / 2, H / 2))
            group.add(self._hairline((rule_x, H / 2), (rule_x, -H / 2)))
            group.add(self._hairline((-W / 2, rule_y), (strip_left, rule_y)))
            group.add(
                self._hairline((strip_left, rule_y), (W / 2, rule_y), on_ink=True)
            )
            group.add(self._mark((rule_x, footer_y), on_ink=False))

        return group

    def _block(self, left: float, right: float, top: float) -> Rectangle:
        """Return the deep band from ``left`` to ``right``, down from ``top`` to
        the bottom edge.
        """
        bottom = -config.slide_height / 2
        return Rectangle(
            right - left,
            top - bottom,
            pos=(left, top),
            anchor="top-left",
            fill_color="foolscap.ink",
        )

    def _hairline(self, start, end, *, on_ink: bool = False) -> Line:
        """Return a frame hairline, pale where it crosses the deep band."""
        return Line(
            start,
            end,
            stroke_color="foolscap.rule_on_ink" if on_ink else "foolscap.ink",
            stroke_width=self.hairline_width,
        )

    def _mark(self, center, *, on_ink: bool) -> Group:
        """Return the mark: a ring crossed by two hairlines, a registration
        target. On the page the ring is filled with paper and interrupts the
        hairline it sits on.
        """
        r = self.mark_radius
        x, y = center
        color = "foolscap.paper" if on_ink else "foolscap.ink"
        ring = Circle(
            r,
            pos=center,
            fill_color="foolscap.paper",
            fill_opacity=0 if on_ink else 1,
            stroke_color=color,
            stroke_width=0.022,
        )
        reach = 1.7 * r
        return Group(
            [
                ring,
                Line(
                    (x - reach, y),
                    (x + reach, y),
                    stroke_color=color,
                    stroke_width=0.016,
                ),
                Line(
                    (x, y - reach),
                    (x, y + reach),
                    stroke_color=color,
                    stroke_width=0.016,
                ),
                Circle(0.3 * r, pos=center, fill_color=color),
            ]
        )

    # --- Cover --------------------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the title and subtitle standing on the hairline,
        shrunk together when they outgrow the space above it, the authors and
        the date under it on the left, and the logos.

        ``subtitle``, ``author`` and ``date`` each take one line per item of a
        list.
        """
        W, H = config.slide_width, config.slide_height
        left_x = -W / 2 + 1.4
        right_x = W / 2 - self.frame_inset - 0.15 - 0.6
        rule_y = self.cover_rule_y
        stack_bottom = rule_y + 0.8
        subtitle_gap = 0.18

        title_el = Text(
            title,
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            line_gap=0.3,
            max_width=W * 0.7,
        )
        subtitle_els = [
            Text(
                line,
                font=config.get("cover.subtitle.font"),
                fontsize=config.get("cover.subtitle.fontsize"),
                weight=config.get("cover.subtitle.fontweight"),
                fill_color=config.get("cover.subtitle.color"),
                max_width=W * 0.55,
            )
            for line in _lines(props.get("subtitle"))
        ]
        texts = [title_el, *subtitle_els]
        gaps = (
            self.cover_subtitle_space + subtitle_gap * (len(subtitle_els) - 1)
            if subtitle_els
            else 0.0
        )
        self.fit_text_height(texts, H / 2 - 0.55 - stack_bottom - gaps)
        stack = (
            [title_el, VSpace(self.cover_subtitle_space)]
            if subtitle_els
            else [title_el]
        )
        arrange(
            stack + subtitle_els,
            pos=(left_x, stack_bottom),
            anchor="bottom-left",
            gap=subtitle_gap,
        )
        elements = list(texts)

        meta = [
            Text(
                line,
                font=config.get("cover.author.font"),
                fontsize=config.get("cover.author.fontsize"),
                weight=config.get("cover.author.fontweight"),
                fill_color=config.get("cover.author.color"),
                max_width=W * 0.5,
            )
            for line in _lines(props.get("author"))
        ]
        meta += [
            Text(
                line,
                font=config.get("cover.author.font"),
                fontsize=config.get("cover.author.fontsize") - 1,
                weight=config.get("cover.author.fontweight"),
                fill_color="dark_gray",
                letter_spacing=0.08,
                case="upper",
            )
            for line in _lines(props.get("date"))
        ]
        if meta:
            arrange(meta, pos=(left_x, rule_y - 0.6), anchor="top-left", gap=0.25)
            elements += meta

        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices(
                (left_x, rule_y - 0.6), (right_x, -H / 2 + self.cover_band_height + 0.4)
            )
            elements += self.cover_logos(logos, frame)

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    # --- Contents -----------------------------------------------------------
    def _contents_slide(self, title: str, entries) -> None:
        """Build the contents slide: the title and a grid of numbered entries,
        in two columns for two or four entries and in three otherwise, each
        label under its number. Past six entries the grid turns into two
        columns of rows, each label beside its number.
        """
        if not isinstance(entries, (list, tuple)) or not 1 <= len(entries) <= 10:
            raise ValueError(
                "'contents:' takes a list of one to ten entries, e.g. "
                'contents: ["Background", "Methods", "Results"]'
            )
        W, H = config.slide_width, config.slide_height
        left_x = -W / 2 + 1.4
        right_x = W / 2 - self.contents_block_width - 0.8
        grid_top = 1.9
        grid_bottom = -H / 2 + 0.6
        compact = len(entries) > 6
        columns = 2 if compact or len(entries) in (2, 4) else min(len(entries), 3)
        rows = math.ceil(len(entries) / columns)
        column_width = (right_x - left_x) / columns
        row_height = min(2.6, (grid_top - grid_bottom) / rows)

        self._open_slide("contents")
        elements = [
            Text(
                str(title),
                font=config.get("title.font"),
                fontsize=config.get("title.fontsize") + 3,
                weight=config.get("title.fontweight"),
                fill_color=config.get("title.color"),
                max_width=right_x - left_x,
                pos=(left_x, H / 2 - 1.2),
                anchor="top-left",
            )
        ]
        for index, entry in enumerate(entries):
            row, column = divmod(index, columns)
            x = left_x + column * column_width
            y = grid_top - row * row_height
            if compact:
                rule = ((x + 1.05, y + 0.1), (x + 1.05, y - 0.8))
                label_pos, label_width = (x + 1.3, y), column_width - 1.8

            else:
                rule = ((x, y - 0.95), (x + 0.9, y - 0.95))
                label_pos, label_width = (x, y - 1.23), column_width - 0.5
            elements += [
                Text(
                    f"{index + 1:02d}",
                    font=config.get("foolscap.numeral.font"),
                    fontsize=20 if compact else 24,
                    weight="regular",
                    fill_color="foolscap.ink",
                    pos=(x, y),
                    anchor="top-left",
                ),
                Line(
                    *rule, stroke_color="foolscap.ink", stroke_width=self.hairline_width
                ),
                Text(
                    str(entry),
                    weight="bold",
                    fill_color="foolscap.ink",
                    max_width=label_width,
                    pos=label_pos,
                    anchor="top-left",
                ),
            ]
        self.current_slide.add(Group(children=elements))
        self._close_slide()

    # --- Section ------------------------------------------------------------
    def _section_slide(self, lead: str | list | None) -> None:
        """Build the section slide: the number in an outlined box on the page,
        the section title standing on the block's hairline, and the lead under
        it, one line per item of a list. The title and the lead shrink to the
        block's room above and below the hairline.
        """
        W = config.slide_width
        H = config.slide_height
        left_x = -W / 2 + 1.4
        right_x = W / 2 - self.frame_inset - 0.15 - 0.6
        box_w, box_h = 1.55, 1.2
        box_y = (H / 2 + self.section_block_top) / 2

        self._open_slide("section")
        elements = [
            Rectangle(
                box_w,
                box_h,
                pos=(left_x, box_y),
                anchor="center-left",
                fill_opacity=0,
                stroke_color="foolscap.ink",
                stroke_width=0.025,
            ),
            Text(
                f"{self._section_number:02d}",
                font=config.get("foolscap.numeral.font"),
                fontsize=22,
                weight="regular",
                fill_color="foolscap.ink",
                pos=(left_x + box_w / 2, box_y),
                anchor="center",
            ),
            Text(
                config.get("foolscap.section.label"),
                case="upper",
                fontsize=7.5,
                weight="bold",
                letter_spacing=0.25,
                fill_color="foolscap.ink",
                pos=(left_x + box_w + 0.4, box_y),
                anchor="center-left",
            ),
        ]
        title_bottom = self.cover_rule_y + 0.6
        title = Text(
            self._section,
            font=config.get("title.font"),
            fontsize=32,
            weight=config.get("title.fontweight"),
            fill_color="foolscap.paper",
            max_width=W * 0.75,
            text_align="right",
            line_gap=0.3,
            pos=(right_x, title_bottom),
            anchor="bottom-right",
        )
        self.fit_text_height([title], self.section_block_top - 0.45 - title_bottom)
        elements.append(title)
        lead_lines = _lines(lead)
        if lead_lines:
            lead_top = self.cover_rule_y - 0.5
            lead_el = Text(
                "\\\n".join(lead_lines),
                fontsize=11,
                fill_color="foolscap.paper",
                max_width=W * 0.45,
                text_align="right",
                pos=(right_x, lead_top),
                anchor="top-right",
            )
            self.fit_text_height([lead_el], lead_top - (-H / 2 + 1.0))
            elements.append(lead_el)
        self.current_slide.add(Group(children=elements))
        self._close_slide()

    # --- Numbers ------------------------------------------------------------
    def _numbers_slide(self, entries) -> None:
        """Build the numbers slide: the first entry centred on the page, the
        rest in a row of columns on the deep block.
        """
        if (
            not isinstance(entries, (list, tuple))
            or not 1 <= len(entries) <= 4
            or not all(isinstance(e, (list, tuple)) and len(e) == 2 for e in entries)
        ):
            raise ValueError(
                "'numbers:' takes a list of one to four (number, label) pairs, e.g. "
                'numbers: [("412", "patients screened"), ("38%", "responded")]'
            )
        W, H = config.slide_width, config.slide_height
        page_mid = (H / 2 - self.frame_inset + self.numbers_block_top) / 2

        self._open_slide("numbers")
        (head_number, head_label), *rest = entries
        elements = [
            self._stat(
                str(head_number),
                str(head_label),
                at=(0.0, page_mid + 0.35),
                align="center",
                number_fontsize=34,
                number_color="foolscap.ink",
                label_color="black",
                label_width=W * 0.5,
                label_room=page_mid - self.numbers_block_top - 0.4,
            )
        ]
        if rest:
            left = -W / 2 + self.frame_inset
            column_width = (W / 2 - left) / len(rest)
            for index, (number, label) in enumerate(rest):
                elements.append(
                    self._stat(
                        str(number),
                        str(label),
                        at=(left + (index + 0.5) * column_width, -1.2),
                        align="center",
                        number_fontsize=30,
                        number_color="foolscap.paper",
                        label_color="foolscap.paper",
                        label_width=column_width - 1.2,
                        label_room=-1.6 - (-H / 2 + 1.0),
                    )
                )
        self.current_slide.add(Group(children=elements))
        self._close_slide()

    # --- Stat ---------------------------------------------------------------
    def stat(self, number: str, label: str, region: str = "active") -> Group:
        """Add a figure set large in the numeral serif over its label.

        The pair aligns to the horizontal half of the region's anchor: left,
        centred or right.
        """
        target_region = self.resolve_region(region)
        anchor = target_region.anchor
        align = anchor.split("-")[1] if "-" in anchor else "center"
        members = self._stat(
            number,
            label,
            at=(0.0, 0.0),
            align=align,
            number_fontsize=28,
            number_color="foolscap.ink",
            label_color="dark_gray",
            label_width=target_region.width - self.content_indent,
        )
        members.indent = self.content_indent
        self.current_slide.add(members)
        target_region.add(members)
        return members

    def _stat(
        self,
        number: str,
        label: str,
        *,
        at,
        align: str,
        number_fontsize: float,
        number_color: str,
        label_color: str,
        label_width: float,
        label_room: float | None = None,
    ) -> Group:
        """Return a number whose baseline sits at ``at`` over its label, both
        aligned ``align`` on the point. With ``label_room`` the label shrinks
        to that height.
        """
        x, y = at
        label_el = Text(
            label,
            fontsize=config.get("text.fontsize") - 0.5,
            fill_color=label_color,
            max_width=label_width,
            text_align=align,
            pos=(x, y - 0.42),
            anchor=f"top-{align}",
        )
        if label_room is not None:
            self.fit_text_height([label_el], label_room)
        return Group(
            [
                Text(
                    number,
                    font=config.get("foolscap.numeral.font"),
                    fontsize=number_fontsize,
                    weight="regular",
                    fill_color=number_color,
                    pos=(x, y),
                    anchor=f"bottom-{align}",
                ),
                label_el,
            ]
        )

    # --- Footer -------------------------------------------------------------
    def add_footer(self, show_total: bool = False) -> Group:
        """Build the footer: the running section, numbered and cut to
        ``footer_section_length`` characters, beside the mark, and the page
        number at the right.
        """
        members = super().add_footer(show_total)
        if self._section is not None:
            footer_region = self.layout.get("footer")
            section = self._section
            if len(section) > self.footer_section_length:
                cut = section[: self.footer_section_length].rsplit(" ", 1)[0]
                section = f"{cut.rstrip(',;:')}…"
            members.add(
                Text(
                    f"{self._section_number:02d} {section}",
                    case="upper",
                    fontsize=7,
                    weight="bold",
                    letter_spacing=0.18,
                    fill_color="dark_gray",
                    pos=footer_region.get_anchor_point("center-left"),
                    anchor="center-left",
                )
            )
        return members
