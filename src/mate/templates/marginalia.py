"""Marginalia template: A book page with notes in the margin.

A content slide holds a main text column on the left and a narrower margin
column on the right. The title sits at the top of the main column in italic,
the subtitle under it in roman. ``> sidenote`` sets a small gray note in the
margin column behind a red number counted per slide, and ``> margin note``
sets one with no number, which is the caption of a figure placed there with
``region="right_margin"``. The ``wide`` region spans both columns for a table
or a figure that needs the whole measure. A top-level list sets its items on
the left edge of the column and hangs their dashes or numbers to the left of
it.

Colours: re-tinted ``black``, grays, ``white`` and ``red`` +
``marginalia.*`` (paper, note, marker).
Config: the ``table.*`` keys set hairline rules and a regular-weight header.
Fonts: ET Book (the family resolves as ``ETBembo``).
Footer: the page number under the margin column, on its right edge.
Regions: ``content`` is the main column, ``right_margin`` the margin column,
``wide`` both.
Commands: ``> sidenote`` and ``> margin note``.
Defines: ``background``, ``on_slide_start``, ``add_cover``, ``add_title``,
``add_list_item``, ``on_slide_arranged``, ``sidenote``, ``margin_note``.
"""

from __future__ import annotations

import functools

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.drawable import Drawable
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.shapes import Rectangle
from ..elements.text import Text
from ..parser import ListItem, inlines_to_markdown


class PresentationTemplate(PresentationTemplateBase):
    left_margin = 1.3  # left edge of the slide to the main column
    main_width = 9.5  # width of the main column
    gutter = 0.7  # room between the main column and the margin column
    right_margin = 0.9  # margin column to the right edge of the slide
    top_margin = 0.9  # top edge of the slide to the top of the title
    bottom_margin = 1.0  # bottom edge of the slide to the foot of the columns
    title_height = 1.6  # band holding the title and the subtitle
    title_clearance = 0.3  # foot of the band, kept clear above the body
    footer_height = 0.7  # band under the margin column, holding the page number
    note_fontsize = 7.5
    note_line_gap = 0.16
    fonts = ["ETBembo"]
    commands = {
        "sidenote": "set a numbered note in the margin column",
        "margin_note": "set a note with no number in the margin column",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#111111",
                "darker_gray": "#33322e",
                "dark_gray": "#55534d",
                "gray": "#8b8982",
                "white": "#fffff8",
                "red": "#a02c22",
                "marginalia.paper": "#fffff8",
                "marginalia.note": "#66645d",
                "marginalia.marker": "#a02c22",
            }
        )

        font = "ETBembo"
        config.set_multiple(
            {
                "text.font": font,
                "text.fontsize": 10.5,
                "text.line_gap": 0.19,
                "region.content.arrange_gap": 0.42,
                "title.font": font,
                "title.fontweight": "regular",
                "title.fontsize": 16.0,
                "subtitle.font": font,
                "subtitle.fontsize": 10.0,
                "subtitle.color": "black",
                "h3.font": font,
                "h3.fontweight": 600,
                "h3.fontsize": 10.5,
                "h4.font": font,
                "h4.fontweight": 600,
                "h4.fontsize": 10.5,
                "h5.font": font,
                "h5.fontweight": 600,
                "h5.fontsize": 10.5,
                "h6.font": font,
                "h6.fontweight": 600,
                "h6.fontsize": 10.5,
                "cover.title.font": font,
                "cover.title.fontweight": "regular",
                "cover.title.fontsize": 27.0,
                "cover.subtitle.font": font,
                "cover.subtitle.fontsize": 13.0,
                "cover.author.font": font,
                "cover.author.fontsize": 10.0,
                "math.fontsize": 10.5,
                "table.fontsize": 9.5,
                "table.header_fontweight": "regular",
                "table.outer_rule_width": 0.02,
                "table.inner_rule_width": 0.012,
                "table.padding_x": 0.22,
                "table.padding_y": 0.13,
                "list.bullet.symbols": ["dash"],
                "list.bullet.scale": 0.75,
                "list.bullet.gap": 0.2,
                "list.bullet.dash_thickness": 0.02,
                "footer.font": font,
                "footer.fontsize": 8.0,
                "footer.color": "marginalia.note",
            }
        )

        self._sidenote_count = 0
        self._hanging_symbols: list[tuple[Drawable, Text, float]] = []

    def setup_layout(self) -> None:
        W, H = config.slide_width, config.slide_height
        left = -W / 2 + self.left_margin
        main_right = left + self.main_width
        note_left = main_right + self.gutter
        right = W / 2 - self.right_margin
        top = H / 2 - self.top_margin
        content_top = top - self.title_height
        bottom = -H / 2 + self.bottom_margin

        def place(name: str, top_left: tuple, bottom_right: tuple) -> Region:
            (x0, y1), (x1, y0) = top_left, bottom_right
            return (
                self.layout.get(name)
                .set_width(x1 - x0)
                .set_height(y1 - y0)
                .set_center(((x0 + x1) / 2, (y0 + y1) / 2))
            )

        title = place(
            "title", (left, top), (main_right, content_top + self.title_clearance)
        )
        title.set_anchor_default("top-left").set_arrange_gap(0.24)
        place("content", (left, content_top), (main_right, bottom))
        notes = place("right_margin", (note_left, content_top), (right, bottom))
        notes.set_anchor_default("top-left").set_arrange_gap(0.3)
        place("footer", (note_left, bottom), (right, bottom - self.footer_height))
        self.layout.add(
            "wide",
            Region.from_vertices(
                (left, content_top),
                (right, bottom),
                arrange_gap=config.get("region.content.arrange_gap"),
            ),
        )

    def on_slide_start(self) -> None:
        self._sidenote_count = 0
        self._hanging_symbols = []

    def on_slide_arranged(self) -> None:
        """Set each hanging list symbol to the left of the first line of its
        item.
        """
        cap_height = self.cap_height()
        for symbol, text, offset in self._hanging_symbols:
            x, y, width, height = text.get_bbox()
            symbol.move_to((x - width / 2 - offset, y + height / 2 - cap_height / 2))

    def background(self) -> Rectangle:
        """Return a copy of the paper."""
        return self._paper().copy()

    @functools.cache
    def _paper(self) -> Rectangle:
        return Rectangle(
            config.slide_width, config.slide_height, fill_color="marginalia.paper"
        )

    # --- Cover --------------------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the title in italic in the upper part of the main
        column with the subtitle under it, the authors and dates at the foot
        of the column, and the logos. A list for ``subtitle``, ``author`` or
        ``date`` sets one line per item.
        """
        content = self.layout.get("content")
        left = content.left.x
        width = content.width
        top = self.layout.get("title").top.y - 0.9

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
                    max_width=width,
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
            max_width=width,
            line_gap=0.4,
        )
        self.fit_text_height([title_text], 3.0)
        above = [title_text, *lines("subtitle", "cover.subtitle")]
        arrange(above, pos=(left, top), anchor="top-left", gap=0.5)

        below = lines("author", "cover.author") + lines("date", "cover.author")
        if below:
            arrange(below, pos=(left, content.bottom.y), anchor="bottom-left", gap=0.22)

        elements = [*above, *below]
        logos = props.get("logos")
        if logos is not None:
            elements += self.cover_logos(logos, self.layout.get("wide"))

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    # --- Content title ------------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title in italic, and its subtitle in
        roman under it.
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
                style="italic",
                fill_color=config.get("title.color"),
                max_width=title_width,
                line_gap=0.22,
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

    # --- Lists --------------------------------------------------------------
    def add_list_item(
        self,
        item: ListItem,
        *,
        symbol: str | Drawable | None = None,
        spacing: float | None = None,
    ) -> None:
        """Render every block of one list item. A top-level item sets its
        blocks on the ambient content indent and hangs its symbol to the left
        of the first one, ``spacing`` away; the symbol is placed once the
        slide is arranged. A nested item is rendered by the base method.
        """
        if self.list_level != 1:
            super().add_list_item(item, symbol=symbol, spacing=spacing)
            return
        symbol = self.bullet_for_level(1) if symbol is None else symbol
        spacing = config.get("list.bullet.gap") if spacing is None else spacing

        first, *rest = item.blocks
        text = self.add_text(inlines_to_markdown(first.inlines))
        bullet, bullet_width = self.make_bullet(symbol, config.get("text.color"))
        bullet.set_anchor("center")
        bullet.move_to(self.resolve_region("active").get_anchor_point("top-left"))
        self.current_slide.add(bullet)
        self._hanging_symbols.append((bullet, text, bullet_width / 2 + spacing))
        for block in rest:
            self.dispatch_block(block)

    # --- Margin notes -------------------------------------------------------
    def sidenote(self, text: str) -> Text:
        """Set ``text`` as a note in the margin column, behind the next
        number of the slide's count.
        """
        self._sidenote_count += 1
        marker = (
            f'[{self._sidenote_count}][color="marginalia.marker", '
            f"fontsize={self.note_fontsize * 0.8}, shift=(0, 0.07)]"
        )
        return self.margin_note(f"{marker} {text}")

    def margin_note(self, text: str) -> Text:
        """Set ``text`` as a note in the margin column, under what the column
        already holds.
        """
        return self.add_text(
            text,
            "right_margin",
            fontsize=self.note_fontsize,
            fill_color="marginalia.note",
            line_gap=self.note_line_gap,
        )
