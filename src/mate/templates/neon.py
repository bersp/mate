"""Neon template: Black page, thin type and neon details.

A black page lit by one soft radial glow in a corner, thin light type, and
saturated neon strokes. An italic run in a slide, cover or section title
(``# Make builds *cheaper*``) is set in the accent face and colour; inline code
is a dim chip; a table has thin rules and a muted header.
Colours: grays and accents re-tinted for a black page, plus ``neon.*`` (page,
glow, ink, muted, line, panel, tab, chip, chip_ink).
Config: ``neon.accent.font`` and ``neon.accent.color`` style the accent run of
a title; ``neon.branch_colors`` lists the colours a tree gives its branches and
the section eyebrows take in turn; ``neon.code.accent`` colours the line on a
code block's filename tab.
Directives: ``section`` opens a section slide under a ``part n of m`` eyebrow
and names the running section in the footer; ``parts`` declares ``m``;
``glow`` (an anchor or ``none``) and ``glow_color`` place and tint the glow of
every later slide.
Commands: ``> glow : "bottom-left", color="aqua"`` places and tints the glow of
the current slide alone.
Fences: ``markdown tree``, a bullet list of ``label -> explanation`` branches
drawn as a tree.
Fonts: Geist, Geist Mono and Kalam.
Defines: ``background``, ``on_slide_start``, ``add_cover``, ``add_title``,
``add_heading``, ``add_ordered_list``, ``add_footer``, ``add_code``.
"""

from __future__ import annotations

import functools

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.authoring import eval_props
from ..core.directive import Directive
from ..core.drawable import Drawable
from ..core.element import Element, anchor_offsets, measure_all
from ..core.gradient import Gradient
from ..core.template import PresentationTemplateBase
from ..elements.code import Code, corner
from ..elements.group import Group
from ..elements.shapes import Arrow, Circle, HookTip, Line, Rectangle
from ..elements.text import Text
from ..parser.ir import Block, BulletList, Italic, OrderedList, Paragraph
from ..parser.markup import parse_markup
from ..parser.serialize import inlines_to_markdown


def _mix(color: str, base: str, amount: float) -> str:
    """Return the hex ``amount`` of the way from ``base`` to ``color``."""
    a = config.colors.get(color).lstrip("#")
    b = config.colors.get(base).lstrip("#")
    channels = (
        round(
            int(b[i : i + 2], 16)
            + (int(a[i : i + 2], 16) - int(b[i : i + 2], 16)) * amount
        )
        for i in (0, 2, 4)
    )
    return "#" + "".join(f"{channel:02x}" for channel in channels)


def _accent_markup(source: str) -> str:
    """Return ``source`` with every italic run turned into a span in the
    ``neon.accent`` face and colour.
    """
    nodes = parse_markup(source)
    if not any(isinstance(node, Italic) for node in nodes):
        return source
    props = (
        f"font={config.get('neon.accent.font')!r}, "
        f"color={config.get('neon.accent.color')!r}"
    )
    return "".join(
        f"[{inlines_to_markdown(node.children)}][{props}]"
        if isinstance(node, Italic)
        else inlines_to_markdown([node])
        for node in nodes
    )


def _lines(value: str | list[str] | None) -> list[str]:
    """Return a cover property as its list of lines."""
    if value is None:
        return []
    return [value] if isinstance(value, str) else list(value)


def _checked_glow(position: str, where: str) -> str:
    """Return ``position`` when it names a glow position: ``"none"`` or one
    of the nine anchors.
    """
    if position != "none":
        try:
            anchor_offsets(position)
        except ValueError as exc:
            raise ValueError(f"{where} takes 'none' or an anchor: {exc}") from None
    return position


def _checked_glow_color(color: str, where: str) -> str:
    """Return ``color`` when it resolves in the palette."""
    try:
        config.colors.get(color)
    except ValueError as exc:
        raise ValueError(f"{where}: {exc}") from None
    return color


def _bullet_neon_ring(size: float, color: str) -> Drawable:
    return Circle(
        size / 2,
        fill_opacity=0,
        stroke_color=config.get("neon.accent.color"),
        stroke_width=0.022,
    )


class NeonCode(Code):
    """A :class:`Code` drawn as an editor panel under a filename tab.

    The panel carries a hairline border; a ``title`` opens a tab on its top
    left edge, topped by a line in the ``accent`` colour, with the language
    name at the right end of the tab row.

    Parameters
    ----------
    accent : str or None, optional
        Colour of the line on top of the tab (palette name or hex). ``None``
        reads ``neon.code.accent``.
    source, language, title, ...
        See :class:`~mate.elements.code.Code`.
    """

    def __init__(
        self,
        source: str,
        *,
        language: str = "",
        accent: str | None = None,
        **code_kwargs,
    ) -> None:
        self.language = language
        self.accent = config.get("neon.code.accent") if accent is None else accent
        super().__init__(source, language=language, **code_kwargs)

    def build(self) -> list[Element]:
        gutter = 0.0
        if self.numbers:
            digits = len(str(self.numbers_start + len(self.lines) - 1))
            gutter = digits * self.char_width + 2 * self.char_width
        code_x = self.padding + gutter
        tab_height = 0.0 if self.title is None else self.line_step + 0.7 * self.padding
        width = self.width
        if width is None:
            width = code_x + self.max_columns * self.char_width + self.padding
        panel_height = 2 * self.padding + len(self.lines) * self.line_step
        hairline = 0.016

        panel_corners = self.corner_radius
        if self.title is not None:
            panel_corners = {
                name: corner(self.corner_radius, name)
                for name in ("top-right", "bottom-left", "bottom-right")
            }
        members: list[Element] = [
            Rectangle(
                width,
                panel_height,
                corner_radius=panel_corners,
                fill_color=self.bg_color,
                stroke_color="neon.line",
                stroke_width=hairline,
                pos=(0.0, -tab_height),
                anchor="top-left",
            )
        ]
        if self.title is not None:
            tab_width = 2 * self.padding + len(self.title) * self.char_width
            tab_corners = {
                "top-left": corner(self.corner_radius, "top-left"),
                "top-right": corner(self.corner_radius, "top-right"),
            }
            members += [
                Rectangle(
                    tab_width,
                    tab_height,
                    corner_radius=tab_corners,
                    fill_color=self.header_bg_color,
                    stroke_color="neon.line",
                    stroke_width=hairline,
                    pos=(0.0, 0.0),
                    anchor="top-left",
                ),
                # Covers the seam between the tab and the panel border.
                Rectangle(
                    tab_width - hairline,
                    2 * hairline,
                    fill_color=self.header_bg_color,
                    pos=(hairline / 2, -tab_height + hairline),
                    anchor="top-left",
                ),
                Rectangle(
                    tab_width,
                    0.035,
                    corner_radius=tab_corners,
                    fill_color=self.accent,
                    pos=(0.0, 0.0),
                    anchor="top-left",
                ),
                Text(
                    self.title,
                    font=self.font,
                    weight=self.fontweight,
                    fontsize=self.fontsize,
                    fill_color=self.title_color,
                    pos=(self.padding, -tab_height / 2),
                    anchor="center-left",
                ),
            ]
            if self.language:
                members.append(
                    Text(
                        self.language,
                        font=self.font,
                        weight=self.fontweight,
                        fontsize=0.8 * self.fontsize,
                        fill_color=self.numbers_color,
                        pos=(width - self.padding, -tab_height / 2),
                        anchor="center-right",
                    )
                )

        for index, leaves in enumerate(self.lines):
            top_y = (
                -tab_height
                - self.padding
                - index * self.line_step
                - (self.line_step - self.cap_height) / 2
            )
            if self.numbers:
                number = Text(
                    str(self.numbers_start + index),
                    font=self.font,
                    weight=self.fontweight,
                    fontsize=self.fontsize,
                    fill_color=self.numbers_color,
                    pos=(code_x - 2 * self.char_width, top_y),
                    anchor="top-right",
                )
                members.append(number)
                self.reveal_segments[self.line_segments[index]].append(number)
            if leaves:
                text_line = Text(
                    None,
                    font=self.font,
                    weight=self.fontweight,
                    fontsize=self.fontsize,
                    fill_color=self.color,
                    pos=(code_x, top_y),
                    anchor="top-left",
                )
                text_line.take_children(leaves)
                members.append(text_line)
        return members


class PresentationTemplate(PresentationTemplateBase):
    margin = 1.0  # left and right page margin
    fonts = ["Geist", "Geist Mono", "Kalam"]
    directive_properties = {
        "section": "open a section slide with this title, kept in the footer after it",
        "parts": "the number of sections, printed as 'part n of m' over their titles",
        "glow": "where the glow sits from here on: one of the nine anchors, or 'none'",
        "glow_color": "the colour of the glow from here on (palette name or hex)",
    }

    commands = {
        "glow": "the position and tint of this slide's glow",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#050507",
                "darkest_gray": "#16161c",
                "darker_gray": "#3b3a46",
                "dark_gray": "#6f6c7d",
                "gray": "#9d9aab",
                "lighter_gray": "#c9c7d3",
                "lightest_gray": "#e4e2ea",
                "white": "#f4f3f8",
                "red": "#ff4d6d",
                "orange": "#ff8f3f",
                "yellow": "#ffd43b",
                "green": "#a6ff4d",
                "aqua": "#38e8ff",
                "blue": "#5c8dff",
                "purple": "#c980ff",
                "neon.page": "#050507",
                "neon.glow": "#ff2e97",
                "neon.ink": "#ecebf2",
                "neon.muted": "#8a8799",
                "neon.line": "#34333f",
                "neon.panel": "#0c0c11",
                "neon.tab": "#14141b",
                "neon.chip": "#1b1a25",
                "neon.chip_ink": "#d9c4ff",
            }
        )

        config.set_multiple(
            {
                "text.font": "Geist",
                "text.fontweight": 300,
                "text.fontsize": 12.0,
                "text.color": "neon.ink",
                "title.font": "Geist",
                "title.fontweight": 200,
                "title.fontsize": 24.0,
                "title.color": "neon.ink",
                "subtitle.font": "Geist",
                "subtitle.fontweight": 300,
                "subtitle.fontsize": 12.0,
                "subtitle.color": "neon.muted",
                "h3.font": "Geist",
                "h3.fontweight": 400,
                "h3.fontsize": 13.0,
                "h3.color": "aqua",
                "h4.font": "Geist",
                "h4.fontweight": 400,
                "h4.fontsize": 12.0,
                "h4.color": "neon.ink",
                "h5.font": "Geist",
                "h5.fontweight": 400,
                "h5.fontsize": 11.0,
                "h5.color": "neon.muted",
                "h6.font": "Geist",
                "h6.fontweight": 400,
                "h6.fontsize": 11.0,
                "h6.color": "neon.muted",
                "cover.title.font": "Geist",
                "cover.title.fontweight": 200,
                "cover.title.fontsize": 36.0,
                "cover.title.color": "neon.ink",
                "cover.subtitle.font": "Geist",
                "cover.subtitle.fontweight": 300,
                "cover.subtitle.fontsize": 13.0,
                "cover.subtitle.color": "neon.muted",
                "cover.author.font": "Geist Mono",
                "cover.author.fontweight": 400,
                "cover.author.fontsize": 8.0,
                "cover.author.color": "neon.muted",
                "math.color": "neon.ink",
                "code.font": "Geist Mono",
                "code.fontsize": 9.5,
                "code.color": "lighter_gray",
                "code.bg_color": "neon.panel",
                "code.header_bg_color": "neon.tab",
                "code.title_color": "lighter_gray",
                "code.numbers_color": "dark_gray",
                "code.corner_radius": 0.1,
                "code.line_height": 1.4,
                "code.theme": {
                    "keyword": {"color": "red"},
                    "string": {"color": "green"},
                    "comment": {"color": "dark_gray"},
                    "number": {"color": "yellow"},
                    "function": {"color": "aqua"},
                    "builtin": {"color": "purple"},
                    "decorator": {"color": "orange"},
                },
                "code.inline.font": "Geist Mono",
                "code.inline.color": "neon.chip_ink",
                "code.inline.bg_color": "neon.chip",
                "table.fontsize": 11.0,
                "table.header_fontweight": 400,
                "table.header_color": "neon.muted",
                "table.rule_color": "neon.line",
                "table.outer_rule_width": 0.02,
                "table.inner_rule_width": 0.012,
                "table.rules": "rows",
                "table.padding_y": 0.16,
                "list.bullet.symbols": ["neon_ring", "dash", "circle_outline"],
                "list.bullet.gap": 0.3,
                "footer.font": "Geist Mono",
                "footer.fontweight": 400,
                "footer.fontsize": 7.0,
                "footer.color": "dark_gray",
                "neon.accent.font": "Kalam",
                "neon.accent.color": "aqua",
                "neon.branch_colors": [
                    "aqua",
                    "green",
                    "yellow",
                    "orange",
                    "red",
                    "purple",
                ],
                "neon.code.accent": "aqua",
            }
        )
        self.bullet_symbols["neon_ring"] = _bullet_neon_ring

        self._section: str | None = None
        self._part = 0
        self._parts: int | None = None
        self._glow = "top-right"
        self._glow_color = "neon.glow"
        self._building_section = False
        self._slide_glow: str | None = None
        self._slide_glow_color: str | None = None

    def setup_layout(self) -> None:
        inset = self.margin - 0.7
        for name in ("title", "content", "footer"):
            self.layout.get(name).adjust_borders(left=-inset, right=-inset)
        self.layout.get("title").adjust_borders(
            top=-0.4, bottom=-0.15
        ).set_anchor_default("bottom-left").set_arrange_gap(0.22)
        self.layout.get("content").adjust_borders(top=-0.6, bottom=-0.2)
        self.layout.get("footer").adjust_borders(top=-0.05, bottom=0.05)

    # --- Directives and slide state -----------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Move or tint the glow, record the number of parts, open a section
        slide, then run the base directive handling.
        """
        glow = directive.get("glow")
        if glow is not None:
            self._glow = _checked_glow(glow, "the 'glow' directive property")
        glow_color = directive.get("glow_color")
        if glow_color is not None:
            self._glow_color = _checked_glow_color(
                glow_color, "the 'glow_color' directive property"
            )
        parts = directive.get("parts")
        if parts is not None:
            if not isinstance(parts, int) or isinstance(parts, bool) or parts < 1:
                raise ValueError(
                    f"'parts' takes a positive whole number, got {parts!r}"
                )
            self._parts = parts
        section = directive.get("section")
        if section is not None:
            self._section = str(section)
            self._part += 1
            self._building_section = True
            self.new_slide(counted=False)
            self._add_section(self._section)
            self.end_slide()
            self._building_section = False
        super().on_directive(directive)

    def on_slide_start(self) -> None:
        """Drop the glow a ``> glow`` command set on the slide before."""
        self._slide_glow = None
        self._slide_glow_color = None

    def glow(self, position: str | None = None, color: str | None = None) -> None:
        """Move or tint the glow of the current slide alone.

        ``position`` is one of the nine anchors or ``"none"``; ``color`` is a
        palette name or hex. Either left out keeps the deck's value, which the
        ``glow`` and ``glow_color`` directive properties set.
        """
        if position is not None:
            self._slide_glow = _checked_glow(position, "'> glow'")
        if color is not None:
            self._slide_glow_color = _checked_glow_color(color, "'> glow'")

    # --- Background ---------------------------------------------------------
    def background(self) -> Element:
        """Return a copy of the backdrop of the current kind of slide."""
        if self.current_slide.is_cover:
            kind = "cover"
        elif self._building_section:
            kind = "section"
        else:
            kind = "content"
        glow = self._glow if self._slide_glow is None else self._slide_glow
        color = (
            self._glow_color
            if self._slide_glow_color is None
            else self._slide_glow_color
        )
        return self._backdrop(kind, glow, color).copy()

    @functools.cache
    def _backdrop(self, kind: str, glow: str, glow_color: str) -> Element:
        """Return the black page lit by a radial glow centred near ``glow``."""
        W, H = config.slide_width, config.slide_height
        if glow == "none":
            return Rectangle(W, H, fill_color="neon.page")
        radius, peak = {
            "cover": (0.95, 0.42),
            "section": (0.8, 0.32),
            "content": (0.6, 0.22),
        }[kind]
        h_mul, v_mul = anchor_offsets(glow)
        center = (0.08 + 0.84 * h_mul, 0.1 + 0.8 * (1 - v_mul))
        falloff = ((1.0, 0.0), (0.6, 0.25), (0.28, 0.5), (0.08, 0.78), (0.0, 1.0))
        stops = [
            (_mix(glow_color, "neon.page", peak * level), at) for level, at in falloff
        ]
        return Rectangle(
            W, H, fill_color=Gradient.radial(*stops, center=center, radius=radius)
        )

    # --- Cover and section slides ------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the subtitle lines as a lead over the title, a
        neon rule, the authors and the date on one monospace line at the
        bottom left, and the logos.
        """
        W, H = config.slide_width, config.slide_height
        left_x = -W / 2 + self.margin

        subtitles = [
            Text(
                line,
                font=config.get("cover.subtitle.font"),
                fontsize=config.get("cover.subtitle.fontsize"),
                weight=config.get("cover.subtitle.fontweight"),
                fill_color=config.get("cover.subtitle.color"),
                max_width=W * 0.7,
            )
            for line in _lines(props.get("subtitle"))
        ]
        title_el = Text(
            _accent_markup(title),
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            max_width=W - 2 * self.margin,
        )
        self.fit_text_height([title_el], 3.2)
        stack = [
            *subtitles,
            title_el,
            Rectangle(1.1, 0.03, fill_color=config.get("neon.accent.color")),
        ]
        arrange(stack, pos=(left_x, 0.4), anchor="center-left", gap=0.4)

        elements = list(stack)
        meta = [
            ", ".join(_lines(props.get(key)))
            for key in ("author", "date")
            if props.get(key)
        ]
        if meta:
            elements.append(
                Text(
                    "\u00a0\u00a0/\u00a0\u00a0".join(meta),
                    font=config.get("cover.author.font"),
                    fontsize=config.get("cover.author.fontsize"),
                    weight=config.get("cover.author.fontweight"),
                    fill_color=config.get("cover.author.color"),
                    letter_spacing=0.04,
                    pos=(left_x, -H / 2 + 0.9),
                    anchor="bottom-left",
                )
            )
        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices((left_x, H / 2 - 0.9), (-left_x, -H / 2 + 0.9))
            elements += self.cover_logos(logos, frame)

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    def _add_section(self, title: str) -> Group:
        """Build a section slide: the ``part n of m`` eyebrow in the part's
        colour, a short neon rule, and the section title.
        """
        W = config.slide_width
        left_x = -W / 2 + self.margin
        colors = config.get("neon.branch_colors")
        color = colors[(self._part - 1) % len(colors)]
        count = (
            f"part {self._part}"
            if self._parts is None
            else f"part {self._part} of {self._parts}"
        )

        eyebrow = Text(
            f'[//][color="neon.muted"] {count}',
            font=config.get("code.font"),
            fontsize=9,
            weight=400,
            fill_color=color,
            letter_spacing=0.06,
        )
        rule = Rectangle(1.1, 0.03, fill_color=color)
        title_el = Text(
            _accent_markup(title),
            font=config.get("title.font"),
            fontsize=1.4 * config.get("title.fontsize"),
            weight=config.get("title.fontweight"),
            fill_color=config.get("title.color"),
            max_width=W * 0.72,
        )
        self.fit_text_height([title_el], 3.6)
        stack = [eyebrow, rule, title_el]
        arrange(stack, pos=(left_x, 0.2), anchor="center-left", gap=0.38)

        members = Group(children=stack)
        self.current_slide.add(members)
        return members

    # --- Content slides -----------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title, its italic runs in the accent face,
        and the subtitle under it.
        """
        slide = self.current_slide
        title_region = self.layout.get("title")

        members = Group()

        if slide.title is not None:
            title_width = config.get("title.max_width")
            if title_width is None:
                title_width = title_region.width
            title = Text(
                _accent_markup(slide.title),
                font=config.get("title.font"),
                fontsize=config.get("title.fontsize"),
                weight=config.get("title.fontweight"),
                fill_color=config.get("title.color"),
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
        """Render an in-body heading, opening 0.5 cm above it when content
        precedes it in the region.
        """
        if self.resolve_region("active").elements:
            self.add_vspace(0.5)
        return super().add_heading(level, text)

    def add_ordered_list(self, block: OrderedList) -> None:
        """Render a numbered list whose markers are zero-padded numbers in the
        code font.
        """
        self.list_level += 1
        for number, item in enumerate(block.items, start=block.start):
            marker = Text(
                f"{number:02d}",
                font=config.get("code.font"),
                fontsize=0.85 * config.get("text.fontsize"),
                weight=300,
            )
            self.add_list_item(item, symbol=marker)
        self.list_level -= 1

    def add_footer(self, show_total: bool = False) -> Group:
        """Build the footer: the running section at the left and the
        zero-padded page number at the right, both in the ``footer`` role.
        """
        footer_region = self.layout.get("footer")
        if show_total and self.total_slides is None:
            raise ValueError(
                "add_footer(show_total=True) needs a declared total in the presentation"
            )
        number = f"{self.current_slide.number:02d}"
        label = f"{number} / {self.total_slides:02d}" if show_total else number
        style = {
            "font": config.get("footer.font"),
            "fontsize": config.get("footer.fontsize"),
            "weight": config.get("footer.fontweight"),
            "fill_color": config.get("footer.color"),
            "letter_spacing": 0.04,
        }

        members = Group()
        members.add(
            Text(
                label,
                pos=footer_region.get_anchor_point("center-right"),
                anchor="center-right",
                **style,
            )
        )
        if self._section is not None:
            members.add(
                Text(
                    f"{self._part:02d}  {self._section}",
                    pos=footer_region.get_anchor_point("center-left"),
                    anchor="center-left",
                    **style,
                )
            )
        return members

    def add_code(
        self,
        source: str,
        language: str = "",
        options: str = "",
        region: str = "active",
        **code_kwargs,
    ) -> Code:
        """Create a :class:`NeonCode` block and add it to a region and the slide.

        ``options`` is a code fence's verbatim property text; see
        :meth:`resolve_code_options`.
        """
        target_region, kwargs = self.resolve_code_options(
            options, region, code_kwargs, NeonCode
        )
        el = NeonCode(source, language=language, **kwargs)
        el.indent = self.content_indent
        self.current_slide.add(el)
        target_region.add(el)
        return el

    def add_tree(self, blocks: list[Block], args: str) -> Group:
        """Render a ``markdown tree`` body: a bullet list drawn as a tree.

        A top-level item holding a nested list is a root, its nested items the
        branches hanging from a trunk under it; a run of top-level items with
        no nested list are branches of a trunk with no root. A branch reads
        ``label -> explanation``: the label takes the next colour of
        ``neon.branch_colors``, and a muted arrow leads to the explanation.
        ``args`` may carry ``region=<name>``.
        """
        props = eval_props(args)
        target_region = self.resolve_region(props.pop("region", "active"))
        if props:
            raise ValueError(
                f"tree: unknown option {', '.join(map(repr, props))}; "
                "the only option is region"
            )
        if len(blocks) != 1 or not isinstance(blocks[0], BulletList):
            raise ValueError(
                "tree: the body of a 'markdown tree' fence is one bullet list"
            )

        # Each group: (root markup or None, [branch markup, ...]).
        groups: list[tuple[str | None, list[str]]] = []
        for item in blocks[0].items:
            first, *rest = item.blocks
            if (
                not isinstance(first, Paragraph)
                or len(rest) > 1
                or (rest and not isinstance(rest[0], BulletList))
            ):
                raise ValueError(
                    "tree: an item holds one line of text and, for a root, "
                    "one nested bullet list of branches"
                )
            text = inlines_to_markdown(first.inlines)
            if rest:
                branches = []
                for branch in rest[0].items:
                    if len(branch.blocks) != 1 or not isinstance(
                        branch.blocks[0], Paragraph
                    ):
                        raise ValueError(
                            "tree: a branch holds one line of text, "
                            "'label -> explanation'; "
                            "a tree goes one level deep"
                        )
                    branches.append(inlines_to_markdown(branch.blocks[0].inlines))
                groups.append((text, branches))
            elif groups and groups[-1][0] is None:
                groups[-1][1].append(text)
            else:
                groups.append((None, [text]))

        group = self._tree(groups, target_region.width - self.content_indent)
        group.indent = self.content_indent
        self.current_slide.add(group)
        target_region.add(group)
        return group

    def _tree(self, groups: list[tuple[str | None, list[str]]], width: float) -> Group:
        """Return the drawing of a tree, ``width`` cm wide at most."""
        cap = self.cap_height()
        colors = config.get("neon.branch_colors")
        ring = 0.07
        trunk_x = ring + 0.02
        branch_ring_x = trunk_x + 0.65
        label_x = branch_ring_x + ring + 0.25
        row_gap = 0.5
        root_gap = 0.42
        group_gap = 0.55
        arrow_length = 0.42

        roots: list[Text] = []
        rows: list[tuple[Text, str | None, str]] = []  # label, explanation, colour
        for root, branches in groups:
            if root is not None:
                roots.append(Text(root, weight=400, anchor="top-left"))
            for branch in branches:
                label, _, explanation = branch.partition(" -> ")
                color = colors[len(rows) % len(colors)]
                rows.append(
                    (
                        Text(
                            label.strip(),
                            weight=400,
                            fill_color=color,
                            anchor="top-left",
                        ),
                        explanation.strip() or None,
                        color,
                    )
                )
        measure_all(roots + [label for label, _, _ in rows])

        label_width = max(label.get_width() for label, _, _ in rows)
        arrow_x = label_x + label_width + 0.4
        explanation_x = arrow_x + arrow_length + 0.3
        explanations = [
            None
            if explanation is None
            else Text(
                explanation,
                max_width=width - explanation_x,
                anchor="top-left",
            )
            for _, explanation, _ in rows
        ]
        measure_all([el for el in explanations if el is not None])

        members: list[Element] = []
        line_style = {"stroke_color": "neon.line", "stroke_width": 0.018}
        top = 0.0
        row_index = 0
        root_iter = iter(roots)
        for root, branches in groups:
            if root is not None:
                root_text = next(root_iter)
                tick_y = top - cap / 2
                root_text.move_to((trunk_x + ring + 0.25, top))
                members += [
                    Circle(
                        ring,
                        pos=(trunk_x, tick_y),
                        fill_opacity=0,
                        stroke_color="neon.ink",
                        stroke_width=0.02,
                    ),
                    root_text,
                ]
                trunk_top = tick_y - ring - 0.06
                top -= root_text.get_height() + root_gap
            else:
                trunk_top = top + 0.05
            for _ in branches:
                label, _, color = rows[row_index]
                explanation = explanations[row_index]
                row_index += 1
                tick_y = top - cap / 2
                label.move_to((label_x, top))
                members += [
                    Line(
                        (trunk_x, tick_y),
                        (branch_ring_x - ring - 0.05, tick_y),
                        **line_style,
                    ),
                    Circle(
                        2.6 * ring,
                        pos=(branch_ring_x, tick_y),
                        fill_color=color,
                        fill_opacity=0.13,
                    ),
                    Circle(
                        ring,
                        pos=(branch_ring_x, tick_y),
                        fill_opacity=0,
                        stroke_color=color,
                        stroke_width=0.022,
                    ),
                    label,
                ]
                height = label.get_height()
                if explanation is not None:
                    explanation.move_to((explanation_x, top))
                    members += [
                        Arrow(
                            (arrow_x, tick_y),
                            (arrow_x + arrow_length, tick_y),
                            gap=0,
                            tip=HookTip(length=0.1),
                            stroke_color="neon.muted",
                            stroke_width=0.018,
                        ),
                        explanation,
                    ]
                    height = max(height, explanation.get_height())
                trunk_bottom = tick_y
                top -= height + row_gap
            members.append(
                Line((trunk_x, trunk_top), (trunk_x, trunk_bottom), **line_style)
            )
            top += row_gap - group_gap
        return Group(children=members)
