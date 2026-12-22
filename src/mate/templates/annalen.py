"""Annalen template: A page from an old mathematics journal.

Every content slide carries a running head over a hairline: the running
section in italic on the left, the short title of the talk in spaced capitals
in the centre, the page number on the right. The title is centred under it,
with the subtitle in italic; the first title of a section follows its number
("§ 2."). The body is set justified on a text block narrower than the slide.
A ``section:`` directive sets the running section and opens no page. A
``markdown block`` fence sets a statement (theorem, lemma, definition, remark
or proof) with a run-in head, and a proof ends in an open square at the right
edge. The cover is the first page of an article: the title in capitals, a
short rule, the author in spaced capitals, date and ``received`` line in
italic, and an ``abstract`` as a narrow paragraph.
Colours: ``black``, ``dark_gray``, ``gray`` + ``annalen.*`` (paper, ink).
Fonts: Old Standard TT.
Footer: the running head; no line at the foot of the page.
Defines: ``background``, ``add_cover``, ``add_title``, ``add_footer``,
``on_directive``, ``add_block``.
"""

from __future__ import annotations

import functools
from collections.abc import Callable

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.authoring import eval_props
from ..core.directive import Directive
from ..core.element import Element
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.shapes import Line, Rectangle
from ..elements.spacing import VSpace
from ..elements.text import Text
from ..parser import Paragraph, inlines_to_markdown


class PresentationTemplate(PresentationTemplateBase):
    margin = 2.1  # left and right margin of the text block
    head_height = 0.82  # strip at the top holding the running head
    head_rule_gap = 0.2  # between the running head's baseline and its rule
    running_title_share = 0.46  # of the text block, the widest the running title gets
    running_gap = 0.3  # least space between the running section and the running title
    hairline = 0.012  # thickness of every rule
    title_top_gap = 0.45  # between the head rule and the top of the title
    title_height = 1.35
    bottom_margin = 0.65
    statement_gap = 0.5  # space above and below a statement
    # Each kind of statement: the word of its head, whether it is numbered,
    # the weight and style of the head, and the style of the body.
    block_kinds = {
        "theorem": ("Theorem", True, "bold", "normal", "italic"),
        "lemma": ("Lemma", True, "bold", "normal", "italic"),
        "definition": ("Definition", True, "bold", "normal", "normal"),
        "remark": ("Remark", False, "regular", "italic", "normal"),
        "proof": ("Proof", False, "regular", "italic", "normal"),
    }
    fonts = ["Old Standard TT"]
    directive_properties = {
        "section": "the running section, named in the running head and numbered "
        "before the next title",
        "short_title": "the title of the running head, the cover title by default",
        "abstract": "a paragraph in small type under the author block of the cover",
        "received": "a line in italic under the date of the cover",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#141414",
                "dark_gray": "#4a4a48",
                "gray": "#8a8a86",
                "annalen.paper": "#fcfcfa",
                "annalen.ink": "#141414",
            }
        )

        font = "Old Standard TT"
        config.set_multiple(
            {
                "typst.preamble": (
                    "#set par(justify: true)\n"
                    "#show align: it => {"
                    " set par(justify: false) if it.alignment.x != left; it }"
                ),
                "text.font": font,
                "text.fontsize": 10.0,
                "text.line_gap": 0.2,
                "region.content.arrange_gap": 0.34,
                "title.font": font,
                "title.fontweight": "regular",
                "title.fontsize": 13.0,
                "subtitle.font": font,
                "subtitle.fontsize": 10.0,
                "subtitle.color": "black",
                "h3.font": font,
                "h3.fontweight": "bold",
                "h3.fontsize": 10.0,
                "h4.font": font,
                "h4.fontweight": "bold",
                "h4.fontsize": 10.0,
                "h5.font": font,
                "h5.fontweight": "bold",
                "h5.fontsize": 10.0,
                "h6.font": font,
                "h6.fontweight": "bold",
                "h6.fontsize": 10.0,
                "cover.title.font": font,
                "cover.title.fontweight": "regular",
                "cover.title.fontsize": 15.0,
                "cover.subtitle.font": font,
                "cover.subtitle.fontsize": 10.5,
                "cover.author.font": font,
                "cover.author.fontsize": 8.5,
                "math.fontsize": 10.0,
                "table.fontsize": 9.5,
                "table.header_fontweight": "regular",
                "table.outer_rule_width": 0.02,
                "table.inner_rule_width": self.hairline,
                "table.padding_x": 0.4,
                "table.padding_y": 0.14,
                "list.bullet.symbols": ["dash"],
                "list.bullet.scale": 0.6,
                "list.bullet.gap": 0.22,
                "list.bullet.dash_thickness": 0.018,
                "footer.font": font,
                "footer.fontsize": 7.0,
                "footer.color": "black",
            }
        )

        self._short_title: str | None = None
        self._section: str | None = None
        self._running_section_name = ""
        self._section_count = 0
        self._section_opens = False
        self._statement_counts: dict[str, int] = {}
        self._proof_ends: list[tuple[Region, Element, Rectangle]] = []

    def setup_layout(self) -> None:
        W, H = config.slide_width, config.slide_height
        inner_width = W - 2 * self.margin
        head_bottom = H / 2 - self.head_height + self.head_rule_gap
        self.layout.get("footer").set_width(inner_width).set_height(0.3).set_center(
            (0, head_bottom + 0.15)
        ).set_anchor_default("bottom-center")

        title_top = H / 2 - self.head_height - self.title_top_gap
        self.layout.get("title").set_width(inner_width).set_height(
            self.title_height
        ).set_center((0, title_top - self.title_height / 2)).set_anchor_default(
            "top-center"
        ).set_arrange_gap(0.22)

        content_top = title_top - self.title_height
        content_bottom = -H / 2 + self.bottom_margin
        self.layout.get("content").set_width(inner_width).set_height(
            content_top - content_bottom
        ).set_center((0, (content_top + content_bottom) / 2))

    def on_slide_start(self) -> None:
        self._proof_ends = []

    def on_slide_arranged(self) -> None:
        """Move the closing square of every proof to the right edge of its
        region, on the baseline of the proof's last line.
        """
        for region, last, square in self._proof_ends:
            _, y, _, height = last.get_bbox()
            square.move_to((region.right.x, y - height / 2))

    # --- Directives -------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Record the running section and the short title, then run the base
        directive handling.
        """
        section = directive.get("section")
        if section is not None:
            self._section = str(section)
            self._section_count += 1
            self._section_opens = True
        short_title = directive.get("short_title")
        if short_title is None and directive.get("cover"):
            short_title = directive.get("title")
        if short_title is not None:
            self._short_title = self._cut_to_width(
                self._running_title,
                str(short_title),
                self.running_title_share * (config.slide_width - 2 * self.margin),
            )
        if self._section is not None and (section, short_title) != (None, None):
            self._running_section_name = self._cut_to_width(
                self._running_section, self._section, self._running_section_room()
            )
        super().on_directive(directive)

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return a copy of the backdrop of the current kind of slide."""
        return self._backdrop(self.current_slide.is_cover).copy()

    @functools.cache
    def _backdrop(self, is_cover: bool) -> Group:
        """Return a slide backdrop: paper, plus the hairline of the running
        head on a content slide.
        """
        W, H = config.slide_width, config.slide_height
        group = Group(anchor="top-left")
        group.add(Rectangle(W, H, fill_color="annalen.paper"))
        if not is_cover:
            rule_y = H / 2 - self.head_height
            group.add(
                Line(
                    (-W / 2 + self.margin, rule_y),
                    (W / 2 - self.margin, rule_y),
                    stroke_color="annalen.ink",
                    stroke_width=self.hairline,
                )
            )
        return group

    # --- Cover --------------------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover, centred: the title in capitals, the subtitle in
        italic, a short rule, the authors in spaced capitals, the dates and the
        ``received`` line in italic, the ``abstract`` as a narrow paragraph,
        and the logos. A list for ``subtitle``, ``author`` or ``date`` sets
        one line per item.
        """
        W, H = config.slide_width, config.slide_height
        width = W - 2 * self.margin

        def lines(key: str, role: str, **text_kwargs) -> list[Text]:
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
                    text_align="center",
                    **text_kwargs,
                )
                for item in ([value] if isinstance(value, str) else value)
            ]

        title_text = Text(
            title,
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            case="upper",
            letter_spacing=0.08,
            max_width=width,
            text_align="center",
            line_gap=0.3,
        )
        subtitles = lines("subtitle", "cover.subtitle", style="italic")
        self.fit_text_height([title_text, *subtitles], 2.4)

        stack: list[Element] = [title_text]
        for subtitle in subtitles:
            stack += [VSpace(0.32), subtitle]
        stack += [
            VSpace(0.55),
            Rectangle(1.1, self.hairline, fill_color="annalen.ink"),
            VSpace(0.55),
        ]
        for author in lines(
            "author", "cover.author", case="upper", letter_spacing=0.14
        ):
            stack += [author, VSpace(0.24)]
        for line in lines("date", "cover.author", style="italic") + lines(
            "received", "cover.author", style="italic"
        ):
            stack += [line, VSpace(0.2)]
        stack.pop()
        abstract = props.get("abstract")
        if abstract:
            stack += [
                VSpace(0.7),
                Text(
                    f'[Abstract.][style="italic"]\u2002{abstract}',
                    font=config.get("cover.author.font"),
                    fontsize=config.get("cover.author.fontsize") - 0.5,
                    fill_color=config.get("cover.author.color"),
                    max_width=width * 0.72,
                    line_gap=0.17,
                ),
            ]
        arrange(stack, pos=(0, 0.1), anchor="center", width=width)

        elements = [el for el in stack if not isinstance(el, VSpace)]
        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices(
                (-width / 2, H / 2 - 0.8), (width / 2, -H / 2 + 0.7)
            )
            elements += self.cover_logos(logos, frame)

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    # --- Content title ------------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title, centred, and its subtitle in italic
        under it. The first title of a section follows the section's number.
        """
        slide = self.current_slide
        title_region = self.layout.get("title")
        members = Group()

        if slide.title is not None:
            title_width = config.get("title.max_width")
            if title_width is None:
                title_width = title_region.width
            number = ""
            if self._section_opens:
                number = f"§\u00a0{self._section_count}.\u2002"
                self._section_opens = False
            title = Text(
                number + slide.title,
                font=config.get("title.font"),
                fontsize=config.get("title.fontsize"),
                weight=config.get("title.fontweight"),
                fill_color=config.get("title.color"),
                max_width=title_width,
                text_align="center",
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
                style="italic",
                fill_color=config.get("subtitle.color"),
                max_width=subtitle_width,
                text_align="center",
            )
            title_region.add(subtitle)
            members.add(subtitle)

        slide.add(members)
        return members

    # --- Running head -------------------------------------------------------
    def add_footer(self, show_total: bool = False) -> Group:
        """Build the running head: the page number on the right, the short
        title in spaced capitals in the centre and the running section in
        italic on the left.
        """
        members = super().add_footer(show_total)
        head_region = self.layout.get("footer")
        if self._short_title is not None:
            title = self._running_title(self._short_title)
            title.move_to(head_region.center)
            members.add(title)
        if self._section is not None:
            section = self._running_section(self._running_section_name)
            section.set_anchor("center-left")
            section.move_to(head_region.get_anchor_point("center-left"))
            members.add(section)
        return members

    def _running_section(self, name: str) -> Text:
        """Return the section ``name`` as the running head sets it, in italic
        after its number.
        """
        return Text(
            f"§\u00a0{self._section_count}.\u2002{name}",
            font=config.get("footer.font"),
            fontsize=config.get("footer.fontsize"),
            weight=config.get("footer.fontweight"),
            style="italic",
            fill_color=config.get("footer.color"),
        )

    def _running_section_room(self) -> float:
        """Return the width left of the running title, less the gap to it. A
        head with no title keeps the widest one's room free.
        """
        block = config.slide_width - 2 * self.margin
        if self._short_title is None:
            title_width = self.running_title_share * block
        else:
            title_width = self._running_title(self._short_title).get_width()
        return (block - title_width) / 2 - self.running_gap

    def _running_title(self, title: str) -> Text:
        """Return ``title`` as the running head sets it, in spaced capitals."""
        return Text(
            title,
            font=config.get("footer.font"),
            fontsize=config.get("footer.fontsize") * 0.88,
            weight=config.get("footer.fontweight"),
            fill_color=config.get("footer.color"),
            case="upper",
            letter_spacing=0.16,
        )

    @staticmethod
    def _cut_to_width(build: Callable[[str], Text], text: str, room: float) -> str:
        """Return ``text``, cut after a word and closed with an ellipsis when
        the ``Text`` that ``build`` returns for it is wider than ``room``.
        """
        words = text.split()
        for count in range(len(words), 0, -1):
            cut = " ".join(words[:count])
            if count < len(words):
                cut = cut.rstrip(",;:") + "\u00a0…"
            if build(cut).get_width() <= room:
                break
        return cut

    # --- Statements ---------------------------------------------------------
    def add_block(self, blocks: list, args: str) -> None:
        """Render a ``markdown block`` body as a statement with a run-in head.

        ``args`` takes ``kind`` (``"theorem"``, ``"lemma"``, ``"definition"``,
        ``"remark"`` or ``"proof"``), ``title`` (set in roman in parentheses
        after the head) and ``region``. A theorem, a lemma and a definition are
        numbered through the deck, each kind on its own count, with the head
        in bold; a remark and a proof carry an italic head and no number. The
        body of a theorem or a lemma is italic. A proof ends in an open square
        at the right edge of the region, on its last line.
        """
        props = eval_props(args)
        kind = props.pop("kind", "theorem")
        title = props.pop("title", None)
        region = props.pop("region", "active")
        if props:
            raise ValueError(
                f"block: unknown option(s) {', '.join(map(repr, props))}; "
                "valid: kind, title, region"
            )
        if kind not in self.block_kinds:
            raise ValueError(
                f"block: kind {kind!r} is not one of "
                f"{', '.join(map(repr, self.block_kinds))}"
            )
        if not blocks:
            raise ValueError(f"block: the {kind} has no body")

        word, numbered, head_weight, head_style, body_style = self.block_kinds[kind]
        if numbered:
            count = self._statement_counts.get(kind, 0) + 1
            self._statement_counts[kind] = count
            word = f"{word}\u00a0{count}"
        head_props = f'weight="{head_weight}", style="{head_style}"'
        if title is None:
            head = f"[{word}.][{head_props}]"
        else:
            head = f'[{word}][{head_props}] [({title}).][style="normal"]'

        target = self.resolve_region(region)
        if target.elements and not isinstance(target.elements[-1], VSpace):
            self.add_vspace(self.statement_gap, region)
        match blocks[0]:
            case Paragraph(inlines):
                self.add_text(
                    f"{head}\u2002{inlines_to_markdown(inlines)}",
                    region,
                    style=body_style,
                )
                rest = blocks[1:]
            case _:
                self.add_text(head, region, style=body_style)
                rest = blocks
        self.add_fragment(rest, f"region={region!r}, style={body_style!r}")

        if kind == "proof":
            side = 0.62 * self.cap_height()
            square = Rectangle(
                side,
                side,
                anchor="bottom-right",
                fill_opacity=0,
                stroke_color="annalen.ink",
                stroke_width=self.hairline,
            )
            self.current_slide.add(square)
            self._proof_ends.append((target, target.elements[-1], square))
        self.add_vspace(self.statement_gap, region)
