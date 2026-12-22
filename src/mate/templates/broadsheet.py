"""Broadsheet template: A newspaper page.

Titles in Bodoni Moda under a small kicker line, body text in Libre Caslon Text
set in a narrow column right of centre, a hairline at the top of the page and a
double rule at the bottom, and a folio line above the top rule carrying the
dateline and the page number. A page is ``paper``, ``stone`` or ``ink`` (the
inverted page): the ``ground`` directive sets it for every later slide, and
``> ground`` on the first line of a slide sets it for that slide alone.
Tables are agate type: Libre Franklin under a heavy rule, with hairlines
between the rows and the header in the kicker colour.

Colours: ``broadsheet.paper``, ``broadsheet.stone``, ``broadsheet.ink``,
``broadsheet.ink_soft``, ``broadsheet.paper_soft``,
``broadsheet.kicker_on_paper``, ``broadsheet.kicker_on_ink``, and the ground
names ``broadsheet.ground``, ``broadsheet.type``, ``broadsheet.type_soft``,
``broadsheet.kicker`` and ``broadsheet.rule``, which every slide points at the
set of its ground as it opens. Grays and accents re-tinted.
Config: ``broadsheet.kicker.font``, ``.fontsize`` and ``.fontweight`` style
the kicker; ``broadsheet.quote.font`` and ``.fontsize`` the pull quote; the
``footer.*`` keys the folio line.
Fonts: Bodoni Moda, Libre Caslon Text, Libre Franklin.
Regions: ``content`` is the offset column; ``aside`` is the column left of it,
under the title; ``spread`` runs the full measure under the title. ``aside``
and ``spread`` stack from the bottom.
Footer: the dateline and the page number, above the top rule.
Defines: ``background``, ``add_cover``, ``add_title``, ``add_footer``,
the ``ground``, ``kicker`` and ``dateline`` directive properties,
``> ground``, the ``"kicker_dot"`` bullet symbol, and the ``markdown quote``
fence.
"""

from __future__ import annotations

import functools

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.authoring import eval_props
from ..core.directive import Directive
from ..core.drawable import Drawable
from ..core.element import Element
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.shapes import Circle, Rectangle
from ..elements.spacing import VSpace
from ..elements.text import Text
from ..parser import Paragraph, inlines_to_markdown

# The palette entry each ground name points at, per ground.
_GROUNDS = {
    "paper": {
        "broadsheet.ground": "broadsheet.paper",
        "broadsheet.type": "broadsheet.ink",
        "broadsheet.type_soft": "broadsheet.ink_soft",
        "broadsheet.kicker": "broadsheet.kicker_on_paper",
        "broadsheet.rule": "broadsheet.ink",
    },
    "stone": {
        "broadsheet.ground": "broadsheet.stone",
        "broadsheet.type": "broadsheet.ink",
        "broadsheet.type_soft": "broadsheet.ink_soft",
        "broadsheet.kicker": "broadsheet.kicker_on_paper",
        "broadsheet.rule": "broadsheet.ink",
    },
    "ink": {
        "broadsheet.ground": "broadsheet.ink",
        "broadsheet.type": "broadsheet.paper",
        "broadsheet.type_soft": "broadsheet.paper_soft",
        "broadsheet.kicker": "broadsheet.kicker_on_ink",
        "broadsheet.rule": "broadsheet.paper_soft",
    },
}


def _check_ground(name: str, source: str) -> None:
    """Raise a clear error when ``name`` is not a ground; ``source`` is how
    the deck wrote it.
    """
    if name not in _GROUNDS:
        raise ValueError(
            f"{source} names no broadsheet ground; use one of "
            f"{', '.join(map(repr, _GROUNDS))}"
        )


def _as_list(value: str | list[str] | None) -> list[str]:
    """Return a cover property as a list of lines (none for ``None``)."""
    if value is None:
        return []
    return [value] if isinstance(value, str) else list(value)


def _byline(names: list[str]) -> str:
    """Return ``names`` joined as a byline: ``A``, ``A and B``, ``A, B and C``."""
    if len(names) < 2:
        return "".join(names)
    return f"{', '.join(names[:-1])} and {names[-1]}"


class PresentationTemplate(PresentationTemplateBase):
    rule_inset = 0.4  # distance of the page rules from the slide's side edges
    text_inset = 0.65  # distance of the text from the slide's side edges
    top_rule_depth = 0.55  # distance of the top rule from the top edge
    bottom_rule_depth = 0.45  # distance of the double rule from the bottom edge
    hairline = 0.012  # thickness of a page rule
    double_rule_gap = 0.06  # space between the two lines of the double rule
    column_left = 0.95  # left edge of the content column, right of centre
    title_right = -0.6  # right edge of the title, aside and kicker block
    page_pad = 0.4  # space between a rule and the text block it bounds
    under_title = 0.6  # top edge of the aside and spread regions
    fonts = ["Bodoni Moda", "Libre Caslon Text", "Libre Franklin"]
    directive_properties = {
        "ground": "the page of every later slide: 'paper', 'stone' or 'ink'",
        "kicker": "the running kicker, printed above every later title",
        "dateline": "the dateline, printed in the folio line of every later slide",
    }

    commands = {
        "ground": "the page of this slide: paper, stone or ink",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#1b1e24",
                "darkest_gray": "#26282c",
                "darker_gray": "#3b3a37",
                "dark_gray": "#5d5951",
                "gray": "#a8a296",
                "lighter_gray": "#d8d1c4",
                "lightest_gray": "#e8e2d6",
                "white": "#f4efe6",
                "red": "#b4432f",
                "orange": "#c0772c",
                "yellow": "#c09a35",
                "green": "#4d7a57",
                "aqua": "#3b8088",
                "blue": "#3552c4",
                "purple": "#7a4e8c",
                "broadsheet.paper": "#f4efe6",
                "broadsheet.stone": "#e2ddd3",
                "broadsheet.ink": "#1b1e24",
                "broadsheet.ink_soft": "#5d5951",
                "broadsheet.paper_soft": "#a8a296",
                "broadsheet.kicker_on_paper": "#2a45b8",
                "broadsheet.kicker_on_ink": "#93a5f4",
                "broadsheet.ground": "#f4efe6",
                "broadsheet.type": "#1b1e24",
                "broadsheet.type_soft": "#5d5951",
                "broadsheet.kicker": "#2a45b8",
                "broadsheet.rule": "#1b1e24",
            }
        )

        config.set_multiple(
            {
                "text.font": "Libre Caslon Text",
                "text.fontsize": 9.0,
                "text.color": "broadsheet.type",
                "text.line_gap": 0.17,
                "title.font": "Bodoni Moda",
                "title.fontweight": 600,
                "title.fontsize": 21.0,
                "title.color": "broadsheet.type",
                "subtitle.font": "Libre Caslon Text",
                "subtitle.fontsize": 10.0,
                "subtitle.color": "broadsheet.type_soft",
                "h3.font": "Bodoni Moda",
                "h3.fontweight": 600,
                "h3.fontsize": 13.0,
                "h3.color": "broadsheet.type",
                "h4.font": "Libre Franklin",
                "h4.fontweight": 600,
                "h4.fontsize": 8.0,
                "h4.color": "broadsheet.kicker",
                "h5.font": "Libre Caslon Text",
                "h5.fontweight": "bold",
                "h5.fontsize": 9.0,
                "h5.color": "broadsheet.type",
                "h6.font": "Libre Caslon Text",
                "h6.fontweight": "regular",
                "h6.fontsize": 9.0,
                "h6.color": "broadsheet.type_soft",
                "math.font": "New Computer Modern Math",
                "math.fontsize": 10.0,
                "math.color": "broadsheet.type",
                "cover.title.font": "Bodoni Moda",
                "cover.title.fontweight": 600,
                "cover.title.fontsize": 40.0,
                "cover.title.color": "broadsheet.type",
                "cover.subtitle.font": "Libre Caslon Text",
                "cover.subtitle.fontsize": 12.0,
                "cover.subtitle.color": "broadsheet.type_soft",
                "cover.author.font": "Libre Franklin",
                "cover.author.fontweight": 600,
                "cover.author.fontsize": 6.5,
                "cover.author.color": "broadsheet.type_soft",
                "table.font": "Libre Franklin",
                "table.fontweight": "regular",
                "table.fontsize": 7.0,
                "table.header_fontweight": 600,
                "table.header_color": "broadsheet.kicker",
                "table.rules": "rows",
                "table.rule_color": "broadsheet.rule",
                "table.outer_rule_width": 0.035,
                "table.inner_rule_width": 0.008,
                "table.padding_x": 0.18,
                "table.padding_y": 0.12,
                "footer.font": "Libre Franklin",
                "footer.fontweight": "regular",
                "footer.fontsize": 5.5,
                "footer.color": "broadsheet.type_soft",
                "region.content.anchor": "center-left",
                "region.content.arrange_gap": 0.34,
                "image.align": "left",
                "list.bullet.symbols": ["kicker_dot", "dash", "circle_outline"],
                "list.bullet.scale": 0.55,
                "list.bullet.gap": 0.22,
                "list.bullet.dash_thickness": 0.02,
                "broadsheet.kicker.font": "Libre Franklin",
                "broadsheet.kicker.fontweight": 600,
                "broadsheet.kicker.fontsize": 6.5,
                "broadsheet.quote.font": "Bodoni Moda",
                "broadsheet.quote.fontsize": 16.0,
            }
        )

        self.bullet_symbols["kicker_dot"] = self._bullet_kicker_dot
        self._ground_name = "paper"
        self._slide_ground_name = "paper"
        self._kicker: str | None = None
        self._dateline: str | None = None

    def setup_layout(self) -> None:
        W, H = config.slide_width, config.slide_height
        left = -W / 2 + self.text_inset
        right = W / 2 - self.text_inset
        top = H / 2 - self.top_rule_depth - self.page_pad
        bottom = -H / 2 + self.bottom_rule_depth + self.page_pad
        gap = config.get("region.content.arrange_gap")

        title = self.layout.get("title")
        self._set_box(title, left, top, self.title_right, self.under_title - 0.3)
        title.set_anchor_default("top-left").set_arrange_gap(0.18)
        self._set_box(self.layout.get("content"), self.column_left, top, right, bottom)
        self.layout.add(
            "aside",
            Region.from_vertices(
                (left, self.under_title),
                (self.title_right, bottom),
                anchor="bottom-left",
                arrange_gap=gap,
            ),
        )
        self.layout.add(
            "spread",
            Region.from_vertices(
                (left, self.under_title),
                (right, bottom),
                anchor="bottom-left",
                arrange_gap=gap,
            ),
        )

    @staticmethod
    def _set_box(
        region: Region, left: float, top: float, right: float, bottom: float
    ) -> None:
        region.set_center(((left + right) / 2, (top + bottom) / 2))
        region.set_width(right - left)
        region.set_height(top - bottom)

    # --- Ground ---------------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Record the ground, the kicker and the dateline, then run the base
        directive handling.
        """
        ground = directive.get("ground")
        if ground is not None:
            _check_ground(ground, f"'ground: {ground}'")
            self._ground_name = ground
        kicker = directive.get("kicker")
        if kicker is not None:
            self._kicker = str(kicker)
        dateline = directive.get("dateline")
        if dateline is not None:
            self._dateline = str(dateline)
        super().on_directive(directive)

    def on_slide_start(self) -> None:
        """Take the ground the directives hold and point the ground colours at
        its palette entries.
        """
        self._slide_ground_name = self._ground_name
        self._point_ground_colors()

    def _point_ground_colors(self) -> None:
        """Point every ground colour at its palette entry under the slide's
        ground.
        """
        config.colors.set_multiple(
            {
                name: config.colors.get(source)
                for name, source in _GROUNDS[self._slide_ground_name].items()
            }
        )

    def ground(self, name: str) -> None:
        """Give this slide the ``"paper"``, ``"stone"`` or ``"ink"`` page.

        The first line of the slide: the title is built again in the new
        colours, and content already added raises.
        """
        _check_ground(name, f"'> ground : {name!r}'")
        self.check_first_line("ground")
        self._slide_ground_name = name
        self._point_ground_colors()
        self.rebuild_title()

    def _bullet_kicker_dot(self, size: float, color: str) -> Drawable:
        """Return a dot in the kicker colour, whatever ``color`` asks."""
        return Circle(size / 2, fill_color="broadsheet.kicker")

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return a copy of the page of the slide's ground and kind."""
        return self._page(self._slide_ground_name, self.current_slide.is_cover).copy()

    @functools.cache
    def _page(self, ground_name: str, is_cover: bool) -> Group:
        """Return a page: the ground fill, the rules, and on a cover a heavy
        rule over the top hairline.
        """
        W, H = config.slide_width, config.slide_height
        page_color = config.colors.get(_GROUNDS[ground_name]["broadsheet.ground"])
        rule_color = config.colors.get(_GROUNDS[ground_name]["broadsheet.rule"])
        rule_width = W - 2 * self.rule_inset
        top_y = H / 2 - self.top_rule_depth
        bottom_y = -H / 2 + self.bottom_rule_depth

        group = Group(anchor="top-left")
        group.add(Rectangle(W, H, fill_color=page_color))
        rules = [
            (top_y, self.hairline),
            (bottom_y, self.hairline),
            (bottom_y - self.double_rule_gap, self.hairline),
        ]
        if is_cover:
            rules.append((top_y + self.double_rule_gap, 3 * self.hairline))
        for y, thickness in rules:
            group.add(
                Rectangle(rule_width, thickness, pos=(0, y), fill_color=rule_color)
            )
        return group

    # --- Folio --------------------------------------------------------------
    def add_footer(self, show_total: bool = False) -> Group:
        """Build the folio line above the top rule: the dateline at the left,
        the page number at the right, both in the ``footer`` role.
        """
        W, H = config.slide_width, config.slide_height
        if show_total and self.total_slides is None:
            raise ValueError(
                "add_footer(show_total=True) needs a declared total in the presentation"
            )
        number = self.current_slide.number
        label = f"{number} / {self.total_slides}" if show_total else str(number)
        y = H / 2 - self.top_rule_depth / 2 - 0.04
        style = dict(
            case="upper",
            font=config.get("footer.font"),
            fontsize=config.get("footer.fontsize"),
            weight=config.get("footer.fontweight"),
            letter_spacing=0.14,
            fill_color=config.get("footer.color"),
        )

        members = Group()
        members.add(
            Text(
                f"Page {label}",
                pos=(W / 2 - self.text_inset, y),
                anchor="center-right",
                **style,
            )
        )
        if self._dateline:
            members.add(
                Text(
                    self._dateline,
                    pos=(-W / 2 + self.text_inset, y),
                    anchor="center-left",
                    **style,
                )
            )
        return members

    # --- Cover --------------------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: a kicker dot and the date (or the running kicker)
        under the top rule, the title and the subtitle (one line per item) low
        at the left, set smaller when they reach the date, the byline
        over the double rule, and the logos at its right.
        """
        W, H = config.slide_width, config.slide_height
        left_x = -W / 2 + self.text_inset
        kicker_y = H / 2 - self.top_rule_depth - 1.1
        foot_y = -H / 2 + self.bottom_rule_depth + 0.35
        stack_bottom = foot_y + 1.25
        title_gap = 0.6

        elements: list[Element] = []
        line = ", ".join(_as_list(props.get("date"))) or self._kicker
        if line:
            elements += self._kicker_line(line, left_x, kicker_y)

        stack: list[Element] = [
            Text(
                title,
                font=config.get("cover.title.font"),
                fontsize=config.get("cover.title.fontsize"),
                weight=config.get("cover.title.fontweight"),
                fill_color=config.get("cover.title.color"),
                max_width=W * 0.78,
            )
        ]
        subtitles = _as_list(props.get("subtitle"))
        if subtitles:
            stack.append(
                Text(
                    " \\\n".join(subtitles),
                    font=config.get("cover.subtitle.font"),
                    fontsize=config.get("cover.subtitle.fontsize"),
                    weight=config.get("cover.subtitle.fontweight"),
                    style="italic",
                    fill_color=config.get("cover.subtitle.color"),
                    max_width=W * 0.5,
                )
            )
        room = kicker_y - 0.7 - stack_bottom - title_gap * (len(stack) - 1)
        self.fit_text_height(stack, room)
        arrange(stack, pos=(left_x, stack_bottom), anchor="bottom-left", gap=title_gap)
        elements += stack

        authors = _as_list(props.get("author"))
        if authors:
            elements.append(
                Text(
                    f"By {_byline(authors)}",
                    case="upper",
                    font=config.get("cover.author.font"),
                    fontsize=config.get("cover.author.fontsize"),
                    weight=config.get("cover.author.fontweight"),
                    letter_spacing=0.14,
                    fill_color=config.get("cover.author.color"),
                    pos=(left_x, foot_y),
                    anchor="bottom-left",
                )
            )
        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices(
                (left_x, H / 2), (W / 2 - self.text_inset, foot_y)
            )
            elements += self.cover_logos(logos, frame)

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    def _kicker_line(self, text: str, x: float, y: float) -> list[Element]:
        """Return a kicker-coloured dot and ``text`` in the kicker style, the
        dot's left edge at ``x`` and both centred on ``y``.
        """
        dot_radius = 0.06
        return [
            Circle(dot_radius, pos=(x + dot_radius, y), fill_color="broadsheet.kicker"),
            self._kicker_text(
                text, pos=(x + 2 * dot_radius + 0.18, y), anchor="center-left"
            ),
        ]

    def _kicker_text(self, text: str, **text_kwargs) -> Text:
        """Return ``text`` in the kicker style: capitals, tracked, kicker colour."""
        return Text(
            text,
            case="upper",
            font=config.get("broadsheet.kicker.font"),
            fontsize=config.get("broadsheet.kicker.fontsize"),
            weight=config.get("broadsheet.kicker.fontweight"),
            letter_spacing=0.12,
            fill_color="broadsheet.kicker",
            **text_kwargs,
        )

    # --- Content title ------------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title under the running kicker, with the
        subtitle below it.
        """
        slide = self.current_slide
        title_region = self.layout.get("title")
        pieces: list[Text] = []

        if self._kicker:
            pieces.append(self._kicker_text(self._kicker, max_width=title_region.width))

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
            pieces.append(title)
            slide.title_text = title

        members = Group()
        for text in pieces:
            title_region.add(text)
            members.add(text)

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
            title_region.add(VSpace(0.38))
            title_region.add(subtitle)
            members.add(subtitle)

        slide.add(members)
        return members

    # --- Pull quote ---------------------------------------------------------
    def add_quote(self, blocks: list, args: str) -> Group:
        """Render a ``markdown quote`` body as a pull quote.

        The body's paragraphs are the quote, set in the ``broadsheet.quote``
        role across the left part of the region, with a large quotation mark
        in the kicker colour hanging at its left, tops aligned; ``by=`` is the
        attribution, set flush right on the baseline of the quote's last line.
        ``region=`` names the target region, ``spread`` by default.
        """
        props = eval_props(args)
        unknown = sorted(set(props) - {"by", "region"})
        if unknown:
            raise ValueError(
                f"unknown quote option(s) {', '.join(map(repr, unknown))}; "
                "valid: 'by', 'region'"
            )
        lines = []
        for block in blocks:
            if not isinstance(block, Paragraph):
                raise ValueError(
                    "a 'markdown quote' body holds paragraphs only; found a "
                    f"{type(block).__name__}"
                )
            lines.append(inlines_to_markdown(block.inlines))
        if not lines:
            raise ValueError("a 'markdown quote' body needs at least one paragraph")

        target_region = self.resolve_region(props.get("region", "spread"))
        width = target_region.width - self.content_indent
        quote_fontsize = config.get("broadsheet.quote.fontsize")
        mark_fontsize = 3.2 * quote_fontsize
        mark_size = mark_fontsize * 2.54 / 72
        mark = Text(
            "“",
            font=config.get("title.font"),
            fontsize=mark_fontsize,
            weight=config.get("title.fontweight"),
            fill_color="broadsheet.kicker",
            pos=(0.0, 0.0),
            anchor="top-left",
        )
        quote_x = 0.62 * mark_size
        quote = Text(
            " \\\n".join(lines),
            font=config.get("broadsheet.quote.font"),
            fontsize=quote_fontsize,
            style="italic",
            fill_color="broadsheet.type",
            max_width=0.66 * width - quote_x,
            line_gap=0.2,
            pos=(quote_x, 0.0),
            anchor="top-left",
        )
        members = Group([mark, quote])
        attribution = props.get("by")
        if attribution is not None:
            members.add(
                Text(
                    str(attribution),
                    font=config.get("text.font"),
                    fontsize=config.get("text.fontsize") + 2,
                    style="italic",
                    fill_color="broadsheet.kicker",
                    pos=(width, -quote.get_height()),
                    anchor="bottom-right",
                )
            )
        members.indent = self.content_indent
        self.current_slide.add(members)
        target_region.add(members)
        return members
