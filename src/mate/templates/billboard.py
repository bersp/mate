"""Billboard template: Huge, narrow capitals in blue.

Titles are set in an ultra-condensed heavy face, in capitals, enormous and
tightly leaded, stacked at the top left; the body sits in a column on the
right. Pages alternate between a deep and a pale ground of one hue, and the
text takes the other colour of the pair. Labels and the footer are tiny
wide-tracked capitals.
Colours: ``billboard.*`` (deep, pale, deep_ghost, pale_ghost);
``billboard.page``, ``billboard.ink`` and ``billboard.ghost`` hold the colours
of the current page.
Config: ``billboard.ghost.fontsize`` sizes the ghosted title,
``billboard.author_label`` and ``billboard.audience_label`` label the cover
credits.
Fonts: Anton for display type, Barlow for the rest.
Regions: ``title`` (left column), ``content`` (right column), ``aside`` (under
the title), ``wide`` (full width, under the title block).
Directives: ``page`` (``deep``, ``pale`` or ``alternate``, from here on),
``section`` (the running footer label), ``audience`` (the cover's "presented
to" credit).
Commands: ``page color`` (one slide's page, the slide's first line),
``ghost``, ``stat``, ``caption box``, ``rule``.
Defines: ``background``, ``add_cover``, ``add_title``, ``add_heading``,
``add_footer``.
"""

from __future__ import annotations

import functools

from ..composition.layout import Region
from ..config import config
from ..core.directive import Directive
from ..core.element import measure_all, union_bbox
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.shapes import Line, Rectangle
from ..elements.spacing import VSpace
from ..elements.text import Text

_PAGES = ("deep", "pale")
_PT = 2.54 / 72  # one typographic point in cm
# Mean advance of a display capital in em, the estimate behind the long-word
# guard of a title: measuring each word's width costs a query per slide.
_DISPLAY_ADVANCE = 0.47


def _check_page(page: object, written: str) -> str:
    """Return ``page`` when it names a page colour, else raise naming ``written``."""
    if page not in _PAGES:
        raise ValueError(f"{written} is not a billboard page; use 'deep' or 'pale'")
    return page


def _longest_word_fontsize(text: str, fontsize: float, width: float) -> float:
    """Return ``fontsize``, lowered until the longest word of ``text`` set in
    display capitals fits ``width`` cm by the mean-advance estimate.
    """
    longest = max((len(word) for word in text.split()), default=0)
    if longest == 0:
        return fontsize
    return min(fontsize, width / (longest * _DISPLAY_ADVANCE * _PT))


def _cover_lines(value: str | list[str], separator: str) -> str:
    """Join a cover property given as a list into one text."""
    return separator.join(value) if isinstance(value, list) else value


class PresentationTemplate(PresentationTemplateBase):
    margin = 0.75  # distance from the slide edge to the text block
    gutter = 0.6  # space between the title column and the content column
    title_share = 0.475  # share of the slide width taken by the title column
    title_bottom = -1.0  # bottom edge of the ``title`` region
    aside_top = -0.6  # top edge of the ``aside`` region
    wide_top = 0.35  # top edge of the ``wide`` region under a two-line title
    wide_gap = 0.5  # space between the title block and the ``wide`` region
    title_line_gap = 0.12
    cover_line_gap = 0.16
    stat_stroke_width = 0.025
    stat_gap = 0.5  # space above a stat that follows other content
    rule_gap = 0.35  # space on each side of a rule
    heading_gap = 0.4  # space above a heading that follows other content
    fonts = ["Anton", "Barlow"]
    directive_properties = {
        "page": "the page colour from here on: 'deep', 'pale' or 'alternate'",
        "section": "the running section, printed in the footer of every later slide",
        "audience": "who the talk is presented to, on the cover beside the author",
    }

    commands = {
        "page_color": "the page of this slide: deep or pale",
        "ghost": "a text repeated behind the slide, huge, in the ghost colour",
        "stat": "a giant outlined figure with its caption in a thin box",
        "caption_box": "a text in condensed capitals inside a thin outlined box",
        "rule": "a hairline spanning the region",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "billboard.deep": "#1B22A3",
                "billboard.pale": "#E3E6FB",
                "billboard.deep_ghost": "#161C8E",
                "billboard.pale_ghost": "#D3D8F6",
            }
        )

        display, body = "Anton", "Barlow"
        config.set_multiple(
            {
                "text.font": body,
                "text.fontsize": 9.5,
                "text.color": "billboard.ink",
                "text.line_gap": 0.17,
                "title.font": display,
                "title.fontweight": "regular",
                "title.fontsize": 42.0,
                "title.color": "billboard.ink",
                "title.fit_min_scale": 0.55,
                "subtitle.font": body,
                "subtitle.fontweight": 500,
                "subtitle.fontsize": 10.5,
                "subtitle.color": "billboard.ink",
                "h3.font": display,
                "h3.fontweight": "regular",
                "h3.fontsize": 13.0,
                "h3.color": "billboard.ink",
                "h4.font": display,
                "h4.fontweight": "regular",
                "h4.fontsize": 11.0,
                "h4.color": "billboard.ink",
                "h5.font": body,
                "h5.fontweight": 600,
                "h5.fontsize": 9.5,
                "h5.color": "billboard.ink",
                "h6.font": body,
                "h6.fontweight": 600,
                "h6.fontsize": 9.0,
                "h6.color": "billboard.ink",
                "cover.title.font": display,
                "cover.title.fontweight": "regular",
                "cover.title.fontsize": 76.0,
                "cover.title.color": "billboard.ink",
                "cover.subtitle.font": body,
                "cover.subtitle.fontweight": 600,
                "cover.subtitle.fontsize": 10.0,
                "cover.subtitle.color": "billboard.ink",
                "cover.author.font": body,
                "cover.author.fontweight": "regular",
                "cover.author.fontsize": 8.5,
                "cover.author.color": "billboard.ink",
                "cover.logos.anchor": "top-right",
                "math.fontsize": 10.5,
                "math.color": "billboard.ink",
                "table.fontsize": 9.0,
                "table.header_font": display,
                "table.header_fontweight": 600,
                "table.header_case": "upper",
                "table.rules": "rows",
                "table.rule_color": "billboard.ink",
                "table.outer_rule_width": 0.03,
                "table.inner_rule_width": 0.012,
                "table.padding_x": 0.25,
                "table.padding_y": 0.16,
                "list.bullet.symbols": ["square", "dash"],
                "region.content.arrange_gap": 0.3,
                "footer.font": body,
                "footer.fontweight": 600,
                "footer.fontsize": 5.5,
                "footer.color": "billboard.ink",
                "billboard.ghost.fontsize": 150.0,
                "billboard.author_label": "Presented by",
                "billboard.audience_label": "Presented to",
            }
        )

        self._page_mode = "alternate"
        self._pages_started = 0
        self._section: str | None = None
        self._slide_page = "deep"
        self._ghost_text: str | None = None

    def setup_layout(self) -> None:
        W, H = config.slide_width, config.slide_height
        left, right = -W / 2 + self.margin, W / 2 - self.margin
        top, bottom = H / 2 - self.margin, -H / 2 + self.margin + 0.4
        split = left + self.title_share * W

        self._reshape("title", (left, top), (split, self.title_bottom))
        self.layout.get("title").set_anchor_default("top-left").set_arrange_gap(0.35)
        self._reshape("content", (split + self.gutter, top), (right, bottom))
        self._reshape(
            "footer", (left, -H / 2 + self.margin - 0.05), (right, -H / 2 + 0.25)
        )
        self.layout.add(
            "aside",
            Region.from_vertices(
                (left, self.aside_top),
                (split, bottom),
                anchor="bottom-left",
                arrange_gap=0.3,
            ),
        )
        self.layout.add(
            "wide",
            Region.from_vertices(
                (left, self.wide_top),
                (right, bottom),
                anchor="top-left",
                arrange_gap=config.get("region.content.arrange_gap"),
            ),
        )

    def _reshape(self, name: str, top_left: tuple, bottom_right: tuple) -> None:
        """Move the region ``name`` onto the box between two opposite corners."""
        (x0, y0), (x1, y1) = top_left, bottom_right
        self.layout.get(name).set_center(((x0 + x1) / 2, (y0 + y1) / 2)).set_width(
            x1 - x0
        ).set_height(y0 - y1)

    def _place_wide(self, top: float) -> None:
        """Move the ``wide`` region to span the slide from ``top`` down to the
        content's bottom edge.
        """
        content = self.layout.get("content")
        self._reshape(
            "wide",
            (-config.slide_width / 2 + self.margin, top),
            (content.right.x, content.bottom.y),
        )

    # --- Slide state --------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Record the page mode and the running section, then run the base
        directive handling.
        """
        page = directive.get("page")
        if page is not None:
            if page != "alternate":
                _check_page(page, f"'page: {page}'")
            self._page_mode = page
        section = directive.get("section")
        if section is not None:
            self._section = str(section)
        super().on_directive(directive)

    def on_slide_start(self) -> None:
        """Choose the slide's page colour, point the current-page colours at
        it, and put the ``wide`` region under a two-line title.
        """
        if self._page_mode == "alternate":
            page = _PAGES[self._pages_started % 2]
        else:
            page = self._page_mode
        self._pages_started += 1
        self._paint_page(page)
        self._ghost_text = None
        self._place_wide(self.wide_top)

    def _paint_page(self, page: str) -> None:
        """Make ``page`` the slide's page and point the current-page colours
        at it.
        """
        self._slide_page = page
        ink = "pale" if page == "deep" else "deep"
        config.colors.set_multiple(
            {
                "billboard.page": config.colors.get(f"billboard.{page}"),
                "billboard.ink": config.colors.get(f"billboard.{ink}"),
                "billboard.ghost": config.colors.get(f"billboard.{page}_ghost"),
            }
        )

    def page_color(self, page: str) -> None:
        """Set this slide alone on the ``deep`` or ``pale`` page.

        It goes on the slide's first line, before any content: a text takes
        its colour when it is created. The title, built before it, is built
        again.
        """
        _check_page(page, f"'> page color : {page!r}'")
        self.check_first_line("page color")
        self._paint_page(page)
        self.rebuild_title()

    def ghost(self, text: str | None = None) -> None:
        """Repeat ``text`` (the slide title by default) behind the slide, huge,
        in the ghost colour, running off the bottom-right edges.
        """
        self._ghost_text = self.current_slide.title if text is None else text

    def background(self) -> Group:
        """Return the slide's page ground, with its ghosted text when the
        slide has one.
        """
        ground = self._ground(self._slide_page).copy()
        if self._ghost_text is not None:
            W = config.slide_width
            ground.add(
                Text(
                    self._ghost_text,
                    case="upper",
                    font=config.get("title.font"),
                    fontsize=config.get("billboard.ghost.fontsize"),
                    weight=config.get("title.fontweight"),
                    fill_color="billboard.ghost",
                    line_gap=0.2,
                    max_width=W,
                    pos=(0.09 * W, 1.6),
                    anchor="top-left",
                )
            )
        return ground

    @functools.cache
    def _ground(self, page: str) -> Group:
        """Return a full-slide rectangle in the ``page`` colour."""
        W, H = config.slide_width, config.slide_height
        return Group(
            [Rectangle(W, H, fill_color=f"billboard.{page}")], anchor="top-left"
        )

    def on_slide_arranged(self) -> None:
        """Move the ``wide`` region under the arranged title block."""
        wide = self.layout.get("wide")
        title = self.layout.get("title")
        if not wide.elements or not title.elements:
            return
        _, title_y, _, title_h = union_bbox(title.elements)
        self._place_wide(title_y - title_h / 2 - self.wide_gap)
        wide.arrange()

    # --- Cover --------------------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the title stacked at the top left over its ghost,
        the author and audience credits, the date and the subtitle in the
        bottom corners, and the logos at the top right.

        A list of authors or audiences stacks one name per line, a list of
        dates joins on one line, and a list of subtitles stacks one line per
        item. A subtitle item holding an address (``@`` or ``://``) keeps its
        case; the others are set in capitals.
        """
        W, H = config.slide_width, config.slide_height
        left, right = -W / 2 + self.margin, W / 2 - self.margin
        top, bottom = H / 2 - self.margin, -H / 2 + self.margin
        title_width = 0.62 * W

        self._ghost_text = title
        title_el = Text(
            title,
            case="upper",
            font=config.get("cover.title.font"),
            fontsize=_longest_word_fontsize(
                title, config.get("cover.title.fontsize"), title_width
            ),
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            line_gap=self.cover_line_gap,
            max_width=title_width,
            pos=(left, top),
            anchor="top-left",
        )
        self.fit_text_height([title_el], top - (bottom + 2.6), 0.4)
        elements: list = [title_el]

        credits = [
            (label, _cover_lines(name, "\\\n"))
            for label, name in (
                (config.get("billboard.author_label"), props.get("author")),
                (config.get("billboard.audience_label"), props.get("audience")),
            )
            if name
        ]
        credit_x = left + self.title_share * W + self.gutter
        credit_step = (right - credit_x) / max(len(credits), 1)
        for label, name in credits:
            elements += self._credit(
                label, name, (credit_x, bottom + 2.4), credit_step - 0.3
            )
            credit_x += credit_step

        date = props.get("date")
        if date:
            elements.append(
                Text(
                    _cover_lines(date, ", "),
                    font=config.get("cover.author.font"),
                    fontsize=13,
                    weight=config.get("cover.author.fontweight"),
                    fill_color=config.get("cover.author.color"),
                    pos=(left, bottom),
                    anchor="bottom-left",
                )
            )
        subtitle = props.get("subtitle")
        if subtitle:
            lines = subtitle if isinstance(subtitle, list) else [subtitle]
            tagline = [
                Text(
                    line,
                    case=None if "@" in line or "://" in line else "upper",
                    font=config.get("cover.subtitle.font"),
                    fontsize=config.get("cover.subtitle.fontsize"),
                    weight=config.get("cover.subtitle.fontweight"),
                    fill_color=config.get("cover.subtitle.color"),
                    letter_spacing=0.14,
                    max_width=0.68 * W,
                    text_align="right",
                    pos=(right, bottom),
                    anchor="top-right",
                )
                for line in lines
            ]
            measure_all(tagline)
            y = bottom
            for line in reversed(tagline):
                y += line.get_height()
                line.move_to((right, y))
                y += config.get("text.line_gap") + 0.1
            elements += tagline
        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices((left, top), (right, bottom))
            elements += self.cover_logos(logos, frame)

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    def _credit(
        self, label: str, name: str, top_left: tuple, width: float
    ) -> list[Text]:
        """Return a tiny tracked-caps ``label`` with ``name`` under it, wrapped
        at ``width`` cm.
        """
        x, y = top_left
        return [
            self._label(label, (x, y), anchor="top-left"),
            Text(
                name,
                font=config.get("cover.author.font"),
                fontsize=config.get("cover.author.fontsize"),
                weight=config.get("cover.author.fontweight"),
                fill_color=config.get("cover.author.color"),
                max_width=width,
                pos=(x, y - 0.38),
                anchor="top-left",
            ),
        ]

    def _label(self, text: str, pos: tuple, anchor: str) -> Text:
        """Return ``text`` in the tiny wide-tracked capitals of the labels."""
        return Text(
            text,
            case="upper",
            font=config.get("footer.font"),
            fontsize=config.get("footer.fontsize"),
            weight=config.get("footer.fontweight"),
            fill_color=config.get("footer.color"),
            letter_spacing=0.24,
            pos=pos,
            anchor=anchor,
        )

    # --- Title, headings, footer --------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title: enormous tightly leaded capitals
        filling the title column, the subtitle under them.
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
                case="upper",
                font=config.get("title.font"),
                fontsize=_longest_word_fontsize(
                    slide.title, config.get("title.fontsize"), title_width
                ),
                weight=config.get("title.fontweight"),
                fill_color=config.get("title.color"),
                line_gap=self.title_line_gap,
                max_width=title_width,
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

    def add_heading(self, level: int, text: str) -> Text:
        """Render an in-body heading in capitals of the ``h<level>`` role, with
        extra room above it when it follows other content.
        """
        role = f"h{min(max(level, 3), 6)}"
        target_region = self.resolve_region("active")
        if target_region.elements and not isinstance(
            target_region.elements[-1], VSpace
        ):
            target_region.add(VSpace(self.heading_gap))
        return self.add_text(
            text,
            case="upper",
            font=config.get(f"{role}.font"),
            fontsize=config.get(f"{role}.fontsize"),
            weight=config.get(f"{role}.fontweight"),
            fill_color=config.get(f"{role}.color"),
        )

    def add_footer(self, show_total: bool = False) -> Group:
        """Build the footer: the running section at the left and the
        two-digit page number at the right, in tracked capitals.
        """
        footer_region = self.layout.get("footer")
        number = f"{self.current_slide.number:02d}"
        if show_total:
            if self.total_slides is None:
                raise ValueError(
                    "add_footer(show_total=True) needs a declared total in the "
                    "presentation"
                )
            number = f"{number} / {self.total_slides:02d}"

        members = Group()
        members.add(
            self._label(
                number,
                footer_region.get_anchor_point("center-right"),
                anchor="center-right",
            )
        )
        if self._section:
            members.add(
                self._label(
                    self._section,
                    footer_region.get_anchor_point("center-left"),
                    anchor="center-left",
                )
            )
        return members

    # --- Content commands ---------------------------------------------------
    def stat(
        self,
        figure: str,
        caption: str,
        region: str = "active",
        fontsize: float = 56.0,
    ) -> Group:
        """Add a giant ``figure`` drawn in outline with ``caption`` in a thin
        box: beside the figure, out to the region's edge, when the region is
        wide enough, and under it otherwise.
        """
        target_region = self.resolve_region(region)
        room = target_region.width - self.content_indent
        numeral = Text(
            figure,
            font=config.get("title.font"),
            fontsize=fontsize,
            weight=config.get("title.fontweight"),
            fill_opacity=0,
            stroke_color="billboard.ink",
            stroke_width=self.stat_stroke_width,
            pos=(0, 0),
            anchor="top-left",
        )
        measure_all([numeral])
        numeral_width, numeral_height = numeral.get_width(), numeral.get_height()

        gap = 0.25
        beside_width = room - numeral_width - gap
        if beside_width >= 2.6:
            box = self._caption_box(
                caption,
                min(beside_width, 5.0),
                numeral_height,
                (numeral_width + gap, 0),
            )
        else:
            box_width = min(room, max(2.8, 0.75 * numeral_width))
            box = self._caption_box(
                caption, box_width, 0.95, (0, -numeral_height - gap)
            )

        members = Group([numeral, *box])
        members.indent = self.content_indent
        self.current_slide.add(members)
        if target_region.elements:
            target_region.add(VSpace(self.stat_gap))
        target_region.add(members)
        return members

    def caption_box(
        self,
        text: str,
        region: str = "active",
        width: float | None = None,
        height: float = 1.1,
    ) -> Group:
        """Add ``text`` in condensed capitals inside a thin outlined box,
        ``width`` cm wide (the region's width by default).
        """
        target_region = self.resolve_region(region)
        if width is None:
            width = target_region.width - self.content_indent
        members = Group(self._caption_box(text, width, height, (0, 0)))
        members.indent = self.content_indent
        self.current_slide.add(members)
        target_region.add(members)
        return members

    def _caption_box(
        self, text: str, width: float, height: float, top_left: tuple
    ) -> list:
        """Return an outlined ``width`` by ``height`` box at ``top_left`` and
        ``text`` set inside it.
        """
        x, y = top_left
        padding = 0.35
        return [
            Rectangle(
                width,
                height,
                fill_opacity=0,
                stroke_color="billboard.ink",
                stroke_width=self.stat_stroke_width,
                pos=(x, y),
                anchor="top-left",
            ),
            Text(
                text,
                case="upper",
                font=config.get("title.font"),
                fontsize=9.5,
                weight=config.get("title.fontweight"),
                fill_color="billboard.ink",
                line_gap=0.08,
                max_width=width - 2 * padding,
                pos=(x + padding, y - height / 2),
                anchor="center-left",
            ),
        ]

    def rule(self, region: str = "active") -> Line:
        """Add a hairline spanning the region, with room above and below it."""
        target_region = self.resolve_region(region)
        width = target_region.width - self.content_indent
        el = Line(
            (0, 0),
            (width, 0),
            stroke_color="billboard.ink",
            stroke_width=0.015,
        )
        el.indent = self.content_indent
        self.current_slide.add(el)
        target_region.add(VSpace(self.rule_gap))
        target_region.add(el)
        target_region.add(VSpace(self.rule_gap))
        return el
