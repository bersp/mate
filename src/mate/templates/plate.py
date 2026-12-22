"""Plate template: The title goes under the content, like a figure caption.

The content takes the upper part of the slide and the title sits under it as
a caption, below a hairline: the plate number in small capitals, the title in
italic, and the subtitle in small roman type as the caption's explanatory
sentence. ``> plate image`` sets a picture full bleed above the hairline. A
``section:`` directive opens an uncounted section page (a roman numeral where
the plate number goes, the section name in italic). The cover takes an
``image:`` property, a picture set full bleed in its upper part.
Colours: grays + ``plate.*`` (paper, ink, secondary, hairline, accent).
Config: ``plate.text_width`` is the widest line of body text, in cm.
Fonts: Vollkorn, Vollkorn SC for the small capitals.
Footer: the plate number, at the left of the caption.
Defines: ``background``, ``add_cover``, ``add_title``, ``add_footer``,
``add_text``, ``add_bullet_item``, ``on_directive``, ``plate_image``.
"""

from __future__ import annotations

import functools

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.directive import Directive
from ..core.element import Anchor, anchor_offsets
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.image import Image
from ..elements.shapes import Rectangle
from ..elements.text import Text


def _roman(number: int) -> str:
    """Return ``number`` as a lowercase roman numeral."""
    numeral = ""
    for value, symbol in (
        (1000, "m"),
        (900, "cm"),
        (500, "d"),
        (400, "cd"),
        (100, "c"),
        (90, "xc"),
        (50, "l"),
        (40, "xl"),
        (10, "x"),
        (9, "ix"),
        (5, "v"),
        (4, "iv"),
        (1, "i"),
    ):
        count, number = divmod(number, value)
        numeral += symbol * count
    return numeral


class PresentationTemplate(PresentationTemplateBase):
    margin = 1.1  # left and right margin
    top_margin = 0.7
    caption_height = 2.0  # depth of the band under the hairline
    caption_inset = 0.4  # hairline to the top of the caption's capitals
    bottom_margin = 0.5
    label_width = 1.75  # column of the plate number, at the left of the caption
    rule_width = 0.018
    cover_image_bottom = 0.2  # lower edge of the cover's picture
    fonts = ["Vollkorn", "Vollkorn SC"]
    directive_properties = {
        "section": "open a section page holding this name",
        "image": "a picture set full bleed in the upper part of the cover",
        "image_keep": "the part of the cover picture its crop keeps: an anchor name",
    }
    commands = {
        "plate_image": "set a picture full bleed above the caption, cropped to fill",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#22201c",
                "darkest_gray": "#33302a",
                "darker_gray": "#48443c",
                "dark_gray": "#625c51",
                "gray": "#8b8477",
                "light_gray": "#b3ada0",
                "lighter_gray": "#d0cbbf",
                "lightest_gray": "#e4e1d8",
                "white": "#f2f0ea",
                "plate.paper": "#f2f0ea",
                "plate.ink": "#22201c",
                "plate.secondary": "#7a7366",
                "plate.hairline": "#aaa497",
                "plate.accent": "#56683a",
            }
        )

        font = "Vollkorn"
        small_caps = "Vollkorn SC"
        config.set_multiple(
            {
                "plate.text_width": 9.4,
                "typst.preamble": '#set text(number-type: "lining")',
                "text.font": font,
                "text.fontsize": 10.5,
                "text.color": "plate.ink",
                "text.line_gap": 0.2,
                "region.content.arrange_gap": 0.3,
                "title.font": font,
                "title.fontweight": "regular",
                "title.fontsize": 13.0,
                "title.color": "plate.ink",
                "title.fit_min_scale": 0.75,
                "subtitle.font": font,
                "subtitle.fontsize": 8.5,
                "subtitle.color": "plate.secondary",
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
                "cover.title.fontsize": 25.0,
                "cover.title.color": "plate.ink",
                "cover.subtitle.font": font,
                "cover.subtitle.fontsize": 11.5,
                "cover.subtitle.color": "plate.ink",
                "cover.author.font": small_caps,
                "cover.author.fontsize": 8.5,
                "cover.author.color": "plate.secondary",
                "cover.logos.height": 0.8,
                "table.fontsize": 9.5,
                "table.header_font": small_caps,
                "table.header_fontweight": "regular",
                "table.header_case": "lower",
                "table.header_color": "plate.secondary",
                "table.rule_color": "plate.hairline",
                "table.outer_rule_width": 0.018,
                "table.inner_rule_width": 0.018,
                "table.padding_x": 0.22,
                "table.padding_y": 0.16,
                "list.bullet.symbols": ["dash", "dash", "dash"],
                "list.bullet.dash_thickness": 0.028,
                "list.bullet.scale": 0.75,
                "list.bullet.gap": 0.2,
                "footer.font": small_caps,
                "footer.fontsize": 8.5,
                "footer.color": "plate.accent",
            }
        )

        self._section_count = 0
        self._label: Text | None = None

    def setup_layout(self) -> None:
        W, H = config.slide_width, config.slide_height
        rule_y = -H / 2 + self.caption_height
        inner_width = W - 2 * self.margin

        content_top = H / 2 - self.top_margin
        content_bottom = rule_y + 0.35
        self.layout.get("content").set_width(inner_width).set_height(
            content_top - content_bottom
        ).set_center((0, (content_top + content_bottom) / 2))

        title_top = rule_y - self.caption_inset
        title_bottom = -H / 2 + self.bottom_margin
        self.layout.get("title").set_width(inner_width - self.label_width).set_height(
            title_top - title_bottom
        ).set_center((self.label_width / 2, (title_top + title_bottom) / 2)).set_anchor(
            "top-left"
        ).set_anchor_default("top-left").set_arrange_gap(0.2)

    def on_slide_start(self) -> None:
        self._label = None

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
        """Build an uncounted page holding ``name`` at the caption, under the
        section's roman numeral.
        """
        self.new_slide(name, counted=False)
        slide = self.current_slide
        title_region = self.layout.get("title")
        name_text = Text(
            name,
            font=config.get("title.font"),
            fontsize=20,
            weight=config.get("title.fontweight"),
            style="italic",
            fill_color=config.get("title.color"),
            max_width=title_region.width,
            line_gap=0.18,
        )
        title_region.add(name_text)
        slide.add(name_text)
        slide.title_text = name_text
        self._label = self._caption_label(_roman(self._section_count), scale=1.5)
        slide.add(self._label)
        self.end_slide()

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return a copy of the backdrop of the current kind of slide."""
        return self._backdrop(self.current_slide.is_cover).copy()

    @functools.cache
    def _backdrop(self, is_cover: bool) -> Group:
        """Return a slide backdrop: paper, and the hairline over the caption
        on every slide but a cover.
        """
        W, H = config.slide_width, config.slide_height
        group = Group(anchor="top-left")
        group.add(Rectangle(W, H, fill_color="plate.paper"))
        if not is_cover:
            group.add(self._hairline())
        return group

    def _hairline(self) -> Rectangle:
        """Return the rule over the caption, across the text width."""
        W, H = config.slide_width, config.slide_height
        return Rectangle(
            W - 2 * self.margin,
            self.rule_width,
            pos=(-W / 2 + self.margin, -H / 2 + self.caption_height),
            anchor="top-left",
            fill_color="plate.hairline",
        )

    def _filled_image(self, path: str, bottom: float, keep: Anchor) -> Image:
        """Return the picture at ``path`` spanning the slide's width from its
        top edge down to ``bottom``, cropped to those proportions about the
        ``keep`` point of the file.
        """
        W, H = config.slide_width, config.slide_height
        height = H / 2 - bottom
        h_mul, v_mul = anchor_offsets(keep)
        natural = Image(path)
        image_aspect = natural.get_width() / natural.get_height()
        area_aspect = W / height
        if image_aspect > area_aspect:
            share = area_aspect / image_aspect
            crop = ((1 - share) * h_mul, 0.0, share, 1.0)
        else:
            share = image_aspect / area_aspect
            crop = (0.0, (1 - share) * (1 - v_mul), 1.0, share)
        return Image(
            path, width=W, height=height, crop=crop, pos=(0, H / 2), anchor="top-center"
        )

    def plate_image(self, path: str, keep: Anchor = "center") -> Image:
        """Set the picture at ``path`` full bleed above the caption.

        The picture spans the slide's width from its top edge down to the
        hairline and is cropped to fill that area. ``keep`` is the part of
        the file the crop holds on to, one of the nine anchors:
        ``"bottom-center"`` keeps the lower edge and cuts from the top.
        """
        picture = self._filled_image(
            path, -config.slide_height / 2 + self.caption_height, keep
        )
        self.current_slide.add(picture)
        return picture

    # --- Cover --------------------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the ``image`` picture or the logos in the upper
        part, the title and subtitle over the hairline, the authors and dates
        under it. A list for ``subtitle``, ``author`` or ``date`` sets one
        line per item.
        """
        W, H = config.slide_width, config.slide_height
        left = -W / 2 + self.margin
        inner_width = W - 2 * self.margin
        rule_y = -H / 2 + self.caption_height

        def lines(key: str, role: str, max_width: float | None = None) -> list[Text]:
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
                    letter_spacing=0.04 if role == "cover.author" else None,
                    max_width=max_width,
                )
                for item in ([value] if isinstance(value, str) else value)
            ]

        elements: list = []
        image = props.get("image")
        if image is not None:
            elements.append(
                self._filled_image(
                    image, self.cover_image_bottom, props.get("image_keep", "center")
                )
            )

        title_text = Text(
            title,
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            style="italic",
            fill_color=config.get("cover.title.color"),
            max_width=inner_width,
            line_gap=0.2,
        )
        subtitles = lines("subtitle", "cover.subtitle", inner_width)
        above = [title_text, *subtitles]
        gaps = [0.34] * bool(subtitles) + [0.16] * (len(subtitles) - 1)
        room = (self.cover_image_bottom - 0.45) - (rule_y + 0.45) - sum(gaps)
        self.fit_text_height(above, room)
        y = rule_y + 0.45
        for text, gap in zip(reversed(above), [*reversed(gaps), 0.0]):
            text.set_anchor("bottom-left")
            text.move_to((left, y))
            y += text.get_height() + gap
        elements += above
        elements.append(self._hairline())

        below = lines("author", "cover.author") + lines("date", "cover.author")
        if below:
            arrange(
                below,
                pos=(left, rule_y - self.caption_inset),
                anchor="top-left",
                gap=0.2,
            )
            elements += below

        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices(
                (left, H / 2 - self.top_margin), (-left, self.cover_image_bottom)
            )
            elements += self.cover_logos(logos, frame)

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    # --- Caption ------------------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's caption: the title in italic and the
        subtitle under it, right of the plate number's column.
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
                line_gap=0.14,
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
                line_gap=0.16,
            )
            title_region.add(subtitle)
            members.add(subtitle)

        slide.add(members)
        return members

    def add_footer(self, show_total: bool = False) -> Group:
        """Build the plate number, set at the left of the caption once the
        slide is arranged.
        """
        self._label = self._caption_label(f"plate {self.current_slide.number}")
        return Group(children=[self._label])

    def _caption_label(self, words: str, scale: float = 1.0) -> Text:
        """Return ``words`` in the small capitals of the caption's left
        column, at ``scale`` times the footer size.
        """
        W, H = config.slide_width, config.slide_height
        return Text(
            words,
            font=config.get("footer.font"),
            fontsize=config.get("footer.fontsize") * scale,
            weight=config.get("footer.fontweight"),
            fill_color=config.get("footer.color"),
            letter_spacing=0.06,
            pos=(
                -W / 2 + self.margin,
                -H / 2 + self.caption_height - self.caption_inset,
            ),
            anchor="top-left",
        )

    def on_slide_arranged(self) -> None:
        """Move the caption's label onto the baseline of the title's first
        line.
        """
        title = self.current_slide.title_text
        if self._label is None or title is None:
            return
        capital = Text("H", font=title.font, fontsize=title.fontsize, style="italic")
        _, y, _, height = title.get_bbox()
        self._label.set_anchor("bottom-left")
        self._label.move_to(
            (
                self._label.get_bbox()[0] - self._label.get_width() / 2,
                y + height / 2 - capital.get_height(),
            )
        )

    # --- Body text ----------------------------------------------------------
    def _text_width(self, region: str, text_kwargs: dict) -> None:
        """Cap the wrap width of a text added to ``region`` at
        ``plate.text_width``.
        """
        available = self.resolve_region(region).width - self.content_indent
        widest = config.get("plate.text_width") - self.content_indent
        if available > widest:
            text_kwargs.setdefault("max_width", widest)

    def add_text(self, text: str, region: str = "active", **text_kwargs) -> Text:
        """Add a wrapped text whose lines run no wider than
        ``plate.text_width``.
        """
        self._text_width(region, text_kwargs)
        return super().add_text(text, region, **text_kwargs)

    def add_bullet_item(
        self, text: str, *, region: str = "active", **text_kwargs
    ) -> Group:
        """Add a bullet item whose lines run no wider than
        ``plate.text_width``.
        """
        self._text_width(region, text_kwargs)
        return super().add_bullet_item(text, region=region, **text_kwargs)
