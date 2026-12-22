"""Afterglow template: Dark page with orange glows in the corners.

A near-black page carries soft ember and amber glows bleeding in from its
corners. A cover directive carrying ``break: True`` draws a break slide: the
whole page an amber-to-ember gradient with dark type and a running chapter
number. The pitch slide kinds are commands that fill a region (a grid cell,
typically); a tile takes one of three styles: ``dark``, ``fade`` (a vertical
gradient from ember into the dark) and ``glow`` (the break slide's gradient).
Directives: ``glow:`` (``corner``, ``rise``, ``edge`` or ``none``) places the
glows of every later slide; ``section:`` sets the running eyebrow above every
later title; ``break: True`` on a cover directive draws it as a break slide.
Commands: ``> glow`` places the glows of one slide; ``> stat tile``,
``> feature tile``, ``> ring gauge``, ``> price card`` and ``> bar chart``.
Colours: full palette + ``afterglow.*`` (page, tile, track, rule, ember,
amber, oxblood, text, text_muted, break_text).
Config: ``afterglow.number.font``, ``afterglow.number.fontweight`` and
``afterglow.number.fontsize`` style the big numbers of tiles, gauges and price
cards; ``afterglow.tag.font`` and ``afterglow.tag.fontsize`` the small
monospace labels; ``afterglow.label.fontsize`` the labels of tiles.
Fonts: Bricolage Grotesque, Bricolage Grotesque 96pt and IBM Plex Mono.
Footer: the zero-padded page number in IBM Plex Mono.
Defines: ``background``, ``add_cover``, ``add_title``, ``add_footer``.
"""

from __future__ import annotations

import functools
import math

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.directive import Directive
from ..core.element import Element, measure_all
from ..core.gradient import Gradient
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.shapes import Arc, Circle, Line, Rectangle
from ..elements.spacing import VSpace
from ..elements.text import Text

_PT_TO_CM = 2.54 / 72
_MONO_ADVANCE = 0.6  # advance of an IBM Plex Mono glyph, in em
# Advance of a Bricolage Grotesque 96pt ExtraBold figure, with room for a % sign,
# in em.
_DIGIT_ADVANCE = 0.68
_GLOWS = ("corner", "rise", "edge", "none")
_TILE_STYLES = ("dark", "fade", "glow")


def _translucent(color: str, opacity: float) -> str:
    """Return the colour ``color`` (palette name or hex) as an 8-digit hex at
    ``opacity``.
    """
    digits = config.colors.get(color).lstrip("#")
    if len(digits) in (3, 4):
        digits = "".join(digit * 2 for digit in digits)
    return f"#{digits[:6]}{round(opacity * 255):02x}"


def _corner_glow(
    core: str, halo: str, corner: str, reach_x: float, reach_y: float, peak: float
) -> Rectangle:
    """Return a radial glow centred on the slide's ``corner`` (``"top-left"``,
    ``"top-right"``, ``"bottom-left"`` or ``"bottom-right"``), reaching
    ``reach_x`` cm along the horizontal edge and ``reach_y`` cm along the
    vertical one: ``core`` at ``peak`` opacity at the corner, turning into
    ``halo`` and fading out at the quarter ellipse.

    The glow is one rectangle with its gradient centred on the slide corner it
    shares: only the part on the slide is drawn.
    """
    W, H = config.slide_width, config.slide_height
    stops = [
        (_translucent(core, peak), 0.0),
        (_translucent(core, peak * 0.75), 0.18),
        (_translucent(halo, peak * 0.7), 0.42),
        (_translucent(halo, peak * 0.3), 0.66),
        (_translucent(halo, peak * 0.07), 0.86),
        (_translucent(halo, 0.0), 1.0),
    ]
    vertical, horizontal = corner.split("-")
    # The gradient centre in the rectangle's own frame: fractions, y down.
    center = (0.0 if horizontal == "left" else 1.0, 0.0 if vertical == "top" else 1.0)
    x = -W / 2 if horizontal == "left" else W / 2
    y = H / 2 if vertical == "top" else -H / 2
    return Rectangle(
        reach_x,
        reach_y,
        pos=(x, y),
        anchor=corner,
        fill_color=Gradient.radial(*stops, center=center, radius=1.0),
    )


def _sweep_paint(arc: Arc) -> Gradient:
    """Return a conic paint for an ``arc`` that starts at the top of its circle
    and turns clockwise: amber where it starts, ember where it ends.
    """
    width, height = arc.get_width(), arc.get_height()
    left, top = arc.pos.x - width / 2, arc.pos.y + height / 2
    circle_center = arc.get_circle_center()
    # The conic's first stop sits a few degrees counterclockwise of the top,
    # out of reach of the round cap that opens the arc.
    lead = 8.0
    start = 1 - lead / 360
    end = max(0.0, start - abs(arc.sweep_angle) / 360)
    return Gradient.conic(
        ("afterglow.ember", end),
        ("afterglow.amber", start),
        center=(
            min(max((circle_center.x - left) / width, 0.0), 1.0),
            min(max((top - circle_center.y) / height, 0.0), 1.0),
        ),
        angle=90 - lead,
    )


def _number_fontsize(value: str, width: float) -> float:
    """Return the ``afterglow.number.fontsize`` value, lowered until the
    longest word of ``value`` fits in ``width`` cm at the advance of a
    display digit.
    """
    longest = max(len(word) for word in value.split())
    return min(
        config.get("afterglow.number.fontsize"),
        width / (longest * _DIGIT_ADVANCE * _PT_TO_CM),
    )


def _lines(value: str | list[str]) -> list[str]:
    """Return a cover property as its list of lines."""
    return [value] if isinstance(value, str) else list(value)


def _bullet_ember_square(size: float, color: str) -> Rectangle:
    # The ember square marks a first-level item whatever the text colour.
    side = size * 0.8
    return Rectangle(side, side, fill_color="afterglow.ember")


class PresentationTemplate(PresentationTemplateBase):
    margin = 0.9  # left and right page margin of titles and content
    tile_radius = 0.12
    tile_padding = 0.4
    price_card_inset = (
        0.3  # how far a plain price card sits inside its slot, top and bottom
    )
    fonts = ["Bricolage Grotesque", "Bricolage Grotesque 96pt", "IBM Plex Mono"]
    directive_properties = {
        "glow": "where the page glows sit on later slides: corner, rise, edge or none",
        "section": "the running section, printed as an eyebrow above every later title",
        "break": "on a cover directive, draw it as a break slide: a gradient page with "
        "dark type",
    }

    commands = {
        "glow": "the page glows of this slide: corner, rise, edge or none",
        "stat_tile": "a tile with a big value over its label",
        "feature_tile": "a tile with a heading and a body",
        "ring_gauge": "a dark tile with a ring lit over a percentage",
        "price_card": "a price card: plan, price and features",
        "bar_chart": "a bar chart, one bar per value",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#0c0806",
                "darkest_gray": "#17100c",
                "darker_gray": "#241913",
                "dark_gray": "#4a3a31",
                "gray": "#8f7e73",
                "lighter_gray": "#c9bbb0",
                "lightest_gray": "#e6dcd3",
                "white": "#f6eee7",
                "red": "#ff6f5e",
                "orange": "#ff8a3d",
                "yellow": "#ffc857",
                "green": "#a8c686",
                "aqua": "#7cc4b4",
                "blue": "#8fa8d8",
                "purple": "#d68fb8",
                "afterglow.page": "#0c0806",
                "afterglow.tile": "#1d1410",
                "afterglow.track": "#3a271d",
                "afterglow.rule": "#2c1f18",
                "afterglow.ember": "#ff5a1f",
                "afterglow.amber": "#ffb43c",
                "afterglow.oxblood": "#7a1d10",
                "afterglow.text": "#f6eee7",
                "afterglow.text_muted": "#a8968a",
                "afterglow.break_text": "#1a0c05",
            }
        )

        body = "Bricolage Grotesque"
        display = "Bricolage Grotesque 96pt"
        mono = "IBM Plex Mono"
        config.set_multiple(
            {
                "text.font": body,
                "text.fontsize": 11.0,
                "text.color": "afterglow.text",
                "text.line_gap": 0.17,
                "region.content.arrange_gap": 0.3,
                "title.font": body,
                "title.fontweight": 600,
                "title.fontsize": 22.0,
                "title.color": "afterglow.text",
                "subtitle.font": body,
                "subtitle.fontsize": 12.0,
                "subtitle.color": "afterglow.text_muted",
                "h3.font": body,
                "h3.fontweight": 600,
                "h3.fontsize": 13.0,
                "h3.color": "afterglow.text",
                "h4.font": body,
                "h4.fontweight": 600,
                "h4.fontsize": 12.0,
                "h4.color": "afterglow.text",
                "h5.font": body,
                "h5.fontweight": 500,
                "h5.fontsize": 11.0,
                "h5.color": "afterglow.amber",
                "h6.font": body,
                "h6.fontweight": 500,
                "h6.fontsize": 10.0,
                "h6.color": "afterglow.text_muted",
                "math.color": "afterglow.text",
                "cover.title.font": display,
                "cover.title.fontweight": 600,
                "cover.title.fontsize": 46.0,
                "cover.title.color": "afterglow.text",
                "cover.subtitle.font": body,
                "cover.subtitle.fontweight": "regular",
                "cover.subtitle.fontsize": 13.0,
                "cover.subtitle.color": "afterglow.text",
                "cover.author.font": body,
                "cover.author.fontsize": 11.0,
                "cover.author.color": "afterglow.text_muted",
                "table.fontsize": 9.5,
                "table.header_fontweight": 600,
                "table.header_color": "afterglow.amber",
                "table.header_bg_color": "afterglow.rule",
                "table.bg_color": "afterglow.tile",
                "table.rules": "rows",
                "table.rule_color": "afterglow.track",
                "table.outer_rule_width": 0.001,
                "table.inner_rule_width": 0.012,
                "table.padding_x": 0.35,
                "table.padding_y": 0.2,
                "table.corner_radius": self.tile_radius,
                "list.bullet.symbols": ["ember_square", "dash", "circle_outline"],
                "footer.font": mono,
                "footer.fontsize": 7.0,
                "footer.color": "afterglow.text_muted",
                "afterglow.number.font": display,
                "afterglow.number.fontweight": 800,
                "afterglow.number.fontsize": 30.0,
                "afterglow.tag.font": mono,
                "afterglow.tag.fontsize": 7.0,
                "afterglow.label.fontsize": 9.5,
            }
        )
        self.bullet_symbols["ember_square"] = _bullet_ember_square

        self._glow_placement = "corner"
        self._slide_glow: str | None = None
        self._section: str | None = None
        self._break_cover = False
        self._break_count = 0

    def setup_layout(self) -> None:
        inset = self.margin - 0.7
        self.layout.get("title").adjust_borders(
            left=-inset, right=-inset, top=-0.5, bottom=0.2
        ).set_anchor_default("top-left").set_arrange_gap(0.3)
        self.layout.get("content").adjust_borders(left=-inset, right=-inset, top=-0.6)
        self.layout.get("footer").adjust_borders(left=-inset, right=-inset)

    # --- Directives ---------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Record the glow placement and the running section, mark a break
        cover, then run the base directive handling.
        """
        glow = directive.get("glow")
        if glow is not None:
            self._glow_placement = self._checked_glow(glow, f"'glow: {glow}'")
        section = directive.get("section")
        if section is not None:
            self._section = section
        if directive.get("break"):
            if not directive.get("cover"):
                raise ValueError(
                    "'break: True' draws a cover as a break slide: add 'cover: True' "
                    "and a 'title:' to the same directive"
                )
            self._break_cover = True
            self._break_count += 1
        super().on_directive(directive)
        self._break_cover = False

    def on_slide_start(self) -> None:
        """Clear the glow placement a ``> glow`` command chose for the slide
        before.
        """
        self._slide_glow = None

    def glow(self, placement: str) -> None:
        """Place the page glows of the current slide alone: ``"corner"``,
        ``"rise"``, ``"edge"`` or ``"none"``.

        The ``glow:`` directive property sets the placement of every later
        slide.
        """
        self._slide_glow = self._checked_glow(placement, f"'> glow : {placement!r}'")

    @staticmethod
    def _checked_glow(placement: str, written: str) -> str:
        """Return ``placement``, raising on a name outside the glow placements;
        ``written`` is the deck text that named it.
        """
        if placement not in _GLOWS:
            raise ValueError(
                f"{written}: {placement!r} is not a glow placement; use one of "
                f"{', '.join(_GLOWS)}"
            )
        return placement

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return a copy of the backdrop of the current kind of slide."""
        if self.current_slide.is_cover:
            kind = "break" if self._break_cover else "cover"
        else:
            kind = self._slide_glow or self._glow_placement
        return self._backdrop(kind).copy()

    @functools.cache
    def _backdrop(self, kind: str) -> Group:
        """Return a slide backdrop: the page and the glows of ``kind``."""
        W, H = config.slide_width, config.slide_height
        group = Group(anchor="top-left")

        if kind == "break":
            group.add(
                Rectangle(
                    W,
                    H,
                    fill_color=Gradient.linear(
                        ("afterglow.amber", 0.0), ("afterglow.ember", 0.85), angle=90
                    ),
                )
            )
            glows = [
                ("afterglow.oxblood", "afterglow.oxblood", "bottom-right", 7, 5.5, 0.45)
            ]
        else:
            group.add(Rectangle(W, H, fill_color="afterglow.page"))
            glows = {
                "cover": [
                    (
                        "afterglow.ember",
                        "afterglow.oxblood",
                        "bottom-left",
                        12,
                        8.5,
                        0.85,
                    ),
                    ("afterglow.ember", "afterglow.oxblood", "top-right", 6.5, 5, 0.4),
                ],
                "corner": [
                    ("afterglow.ember", "afterglow.oxblood", "top-left", 9, 7, 0.7),
                    (
                        "afterglow.ember",
                        "afterglow.oxblood",
                        "bottom-right",
                        5.5,
                        4.5,
                        0.4,
                    ),
                ],
                "rise": [
                    (
                        "afterglow.ember",
                        "afterglow.oxblood",
                        "bottom-left",
                        11,
                        4.5,
                        0.7,
                    ),
                    (
                        "afterglow.ember",
                        "afterglow.oxblood",
                        "bottom-right",
                        13,
                        5.5,
                        0.8,
                    ),
                ],
                "edge": [
                    (
                        "afterglow.ember",
                        "afterglow.oxblood",
                        "bottom-right",
                        6.5,
                        13,
                        0.8,
                    )
                ],
                "none": [],
            }[kind]
        for glow in glows:
            group.add(_corner_glow(*glow))
        if kind == "cover":
            for el in self._cover_ring(W, H):
                group.add(el)
        return group

    def _cover_ring(self, W: float, H: float) -> list[Element]:
        """Return the cover's ring: a faint track and a lit arc ending in a dot,
        cut by the right edge.
        """
        center = (W / 2 - 1.6, 0.9)
        radius = 3.3
        arc = Arc(
            radius,
            90,
            -250,
            circle_center=center,
            stroke_width=0.05,
            stroke_cap="round",
        )
        arc.set_stroke_color(_sweep_paint(arc))
        end = math.radians(90 - 250)
        return [
            Circle(
                radius,
                pos=center,
                fill_opacity=0,
                stroke_color="afterglow.rule",
                stroke_width=0.05,
            ),
            arc,
            Circle(
                0.09,
                pos=(
                    center[0] + radius * math.cos(end),
                    center[1] + radius * math.sin(end),
                ),
                fill_color="afterglow.ember",
            ),
        ]

    # --- Cover and break slides ---------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover, or a break slide when the directive carries
        ``break: True``.
        """
        if self._break_cover:
            return self._add_break(title, props)
        return self._add_opening_cover(title, props)

    def _add_opening_cover(self, title: str, props: dict) -> Group:
        """Build the opening cover: the subtitle over a large title, a rule
        ending in a dot, the authors one per line under it and the date at the
        rule's end.
        """
        W, H = config.slide_width, config.slide_height
        left_x = -W / 2 + self.margin
        rule_y = -H / 2 + 1.55
        rule_end = W * 0.08
        stack_bottom = rule_y + 0.75
        gap = 0.45

        stack = []
        subtitle = props.get("subtitle")
        if subtitle:
            stack.append(
                Text(
                    "\\\n".join(_lines(subtitle)),
                    font=config.get("cover.subtitle.font"),
                    fontsize=config.get("cover.subtitle.fontsize"),
                    weight=config.get("cover.subtitle.fontweight"),
                    fill_color=config.get("cover.subtitle.color"),
                    max_width=W * 0.55,
                )
            )
        fontsize = config.get("cover.title.fontsize")
        title_el = Text(
            title,
            font=config.get("cover.title.font"),
            fontsize=fontsize,
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            max_width=W * 0.62,
            line_gap=fontsize * 0.12 * _PT_TO_CM,
        )
        stack.append(title_el)
        measure_all(stack)
        room = H / 2 - 0.7 - stack_bottom
        if subtitle:
            room -= stack[0].get_height() + gap
        self.fit_text_height([title_el], room, 0.5)
        arrange(stack, pos=(left_x, stack_bottom), anchor="bottom-left", gap=gap)

        elements: list[Element] = list(stack)
        elements += self._rule_with_dot(
            left_x, rule_end, rule_y, "afterglow.text_muted"
        )
        author = props.get("author")
        if author:
            elements.append(
                Text(
                    "\\\n".join(_lines(author)),
                    font=config.get("cover.author.font"),
                    fontsize=config.get("cover.author.fontsize"),
                    weight=config.get("cover.author.fontweight"),
                    fill_color=config.get("cover.author.color"),
                    line_gap=0.12,
                    pos=(left_x, rule_y - 0.45),
                    anchor="top-left",
                )
            )
        date = props.get("date")
        if date:
            elements.append(
                self._tag(
                    ", ".join(_lines(date)), (rule_end, rule_y - 0.45), "top-right"
                )
            )
        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices(
                (left_x, H / 2 - 0.7), (W / 2 - 0.7, -H / 2 + 0.7)
            )
            elements += self.cover_logos(logos, frame)

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    def _add_break(self, title: str, props: dict) -> Group:
        """Build a break slide: a very large title at the top beside the
        chapter number, the subtitle low on the page, a dark rule ending in a
        dot, and the authors and the date under it.
        """
        W, H = config.slide_width, config.slide_height
        left_x = -W / 2 + self.margin
        right_x = W / 2 - self.margin
        top_y = H / 2 - 0.8
        rule_y = -H / 2 + 1.25
        ink = "afterglow.break_text"
        fontsize = 58

        title_el = Text(
            title,
            font=config.get("afterglow.number.font"),
            fontsize=fontsize,
            weight=600,
            fill_color=ink,
            max_width=W - 2 * self.margin - 2.2,
            line_gap=fontsize * 0.1 * _PT_TO_CM,
            pos=(left_x, top_y),
            anchor="top-left",
        )
        elements: list[Element] = [
            Text(
                f"{self._break_count:02d}",
                font=config.get("afterglow.number.font"),
                fontsize=24,
                weight=600,
                fill_color=ink,
                pos=(right_x, top_y),
                anchor="top-right",
            ),
            title_el,
        ]
        room = top_y - rule_y - 0.6
        subtitle = props.get("subtitle")
        if subtitle:
            subtitle_el = Text(
                "\\\n".join(_lines(subtitle)),
                fontsize=14,
                fill_color=ink,
                max_width=W * 0.64,
                pos=(left_x, rule_y + 0.6),
                anchor="bottom-left",
            )
            measure_all([title_el, subtitle_el])
            room -= subtitle_el.get_height() + 0.6
            elements.append(subtitle_el)
        self.fit_text_height([title_el], room, 0.5)
        elements += self._rule_with_dot(left_x, right_x, rule_y, ink)
        for key, x, anchor in (
            ("author", left_x, "top-left"),
            ("date", right_x, "top-right"),
        ):
            value = props.get(key)
            if value:
                elements.append(
                    self._tag(", ".join(_lines(value)), (x, rule_y - 0.35), anchor, ink)
                )

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    @staticmethod
    def _rule_with_dot(
        x_start: float, x_end: float, y: float, color: str
    ) -> list[Element]:
        """Return a hairline from ``x_start`` to ``x_end`` at ``y`` ending in a
        dot.
        """
        return [
            Line((x_start, y), (x_end, y), stroke_color=color, stroke_width=0.015),
            Circle(0.06, pos=(x_end, y), fill_color=color),
        ]

    @staticmethod
    def _tag(
        text: str,
        pos: tuple[float, float] | None = None,
        anchor: str = "center",
        color: str = "afterglow.text_muted",
    ) -> Text:
        """Return ``text`` as a small uppercase monospace label."""
        return Text(
            text,
            case="upper",
            font=config.get("afterglow.tag.font"),
            fontsize=config.get("afterglow.tag.fontsize"),
            weight=500,
            letter_spacing=0.08,
            fill_color=color,
            pos=pos,
            anchor=anchor,
        )

    # --- Title and footer ---------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title under the running section eyebrow."""
        if self._section:
            title_region = self.layout.get("title")
            eyebrow = self._tag(self._section, color="afterglow.ember")
            eyebrow.set_max_width(title_region.width)
            title_region.add(eyebrow)
            self.current_slide.add(eyebrow)
        return super().add_title()

    def add_footer(self, show_total: bool = False) -> Group:
        """Build the footer: the zero-padded page number at the right edge,
        followed by ``/<total>`` with ``show_total``.
        """
        footer_region = self.layout.get("footer")
        label = f"{self.current_slide.number:02d}"
        if show_total:
            if self.total_slides is None:
                raise ValueError(
                    "add_footer(show_total=True) needs a declared total in the "
                    "presentation"
                )
            label += f" / {self.total_slides:02d}"
        members = Group()
        members.add(
            Text(
                label,
                font=config.get("footer.font"),
                fontsize=config.get("footer.fontsize"),
                weight=config.get("footer.fontweight"),
                fill_color=config.get("footer.color"),
                letter_spacing=0.08,
                pos=footer_region.get_anchor_point("center-right"),
                anchor="center-right",
            )
        )
        return members

    # --- Pitch slide kinds --------------------------------------------------
    def stat_tile(
        self,
        value: str,
        label: str,
        region: str = "active",
        *,
        style: str = "dark",
        height: float | None = None,
    ) -> Group:
        """Add a tile filling the region: a big ``value`` at the top and its
        ``label`` at the bottom.

        ``style`` is ``"dark"``, ``"fade"`` or ``"glow"``. The tile spans the
        region's width; ``height`` (cm) defaults to the region's height.
        """
        target_region = self.resolve_region(region)
        width = target_region.width - self.content_indent
        height = target_region.height if height is None else height
        pad = self.tile_padding
        fill, top_color, bottom_color = self._tile_paint(style)
        members = Group(
            [
                self._tile(width, height, fill),
                Text(
                    value,
                    font=config.get("afterglow.number.font"),
                    fontsize=_number_fontsize(value, width - 2 * pad),
                    weight=config.get("afterglow.number.fontweight"),
                    fill_color=top_color,
                    max_width=width - 2 * pad,
                    line_gap=0.12,
                    pos=(pad, -pad),
                    anchor="top-left",
                ),
                Text(
                    label,
                    fontsize=config.get("afterglow.label.fontsize"),
                    fill_color=bottom_color,
                    max_width=width - 2 * pad,
                    line_gap=0.17,
                    pos=(pad, -height + pad),
                    anchor="bottom-left",
                ),
            ]
        )
        return self._stack_in_region(members, target_region)

    def feature_tile(
        self,
        heading: str,
        body: str,
        region: str = "active",
        *,
        style: str = "dark",
        index: str | None = None,
        height: float | None = None,
    ) -> Group:
        """Add a tile filling the region: an optional ``index`` tag and the
        ``heading`` at the top, the ``body`` at the bottom.

        ``style`` is ``"dark"``, ``"fade"`` or ``"glow"``. The tile spans the
        region's width; ``height`` (cm) defaults to the region's height.
        """
        target_region = self.resolve_region(region)
        width = target_region.width - self.content_indent
        height = target_region.height if height is None else height
        pad = self.tile_padding
        fill, top_color, bottom_color = self._tile_paint(style)
        heading_top = -pad
        pieces: list[Element] = [self._tile(width, height, fill)]
        if index is not None:
            tag_color = "afterglow.ember" if style == "dark" else top_color
            pieces.append(self._tag(index, (pad, -pad), "top-left", tag_color))
            heading_top -= 0.55
        pieces += [
            Text(
                heading,
                fontsize=14,
                weight=600,
                fill_color=top_color,
                max_width=width - 2 * pad,
                line_gap=0.12,
                pos=(pad, heading_top),
                anchor="top-left",
            ),
            Text(
                body,
                fontsize=config.get("afterglow.label.fontsize"),
                fill_color=bottom_color,
                max_width=width - 2 * pad,
                line_gap=0.17,
                pos=(pad, -height + pad),
                anchor="bottom-left",
            ),
        ]
        return self._stack_in_region(Group(pieces), target_region)

    def ring_gauge(
        self,
        percent: float,
        label: str,
        region: str = "active",
        *,
        height: float | None = None,
    ) -> Group:
        """Add a dark tile filling the region: a ring lit over ``percent`` of
        its turn around the figure, and the ``label`` under it, or beside it
        when that leaves the ring larger.

        ``percent`` runs from 0 to 100. The tile spans the region's width;
        ``height`` (cm) defaults to the region's height.
        """
        if not 0 <= percent <= 100:
            raise ValueError(f"ring gauge: percent runs from 0 to 100, got {percent!r}")
        target_region = self.resolve_region(region)
        width = target_region.width - self.content_indent
        height = target_region.height if height is None else height
        pad = self.tile_padding
        label_fontsize = config.get("afterglow.label.fontsize")
        label_block = 2 * label_fontsize * _PT_TO_CM * 1.25 + 0.35
        ring_over_label = min(height - 2 * pad - label_block, width - 2 * pad)
        ring_beside_label = min(height - 2 * pad, (width - 2 * pad) * 0.45)
        beside = ring_beside_label > ring_over_label
        if beside:
            ring_space = ring_beside_label
            center = (pad + ring_space / 2, -height / 2)
        else:
            ring_space = ring_over_label
            center = (width / 2, -pad - (height - 2 * pad - label_block) / 2)
        stroke = ring_space * 0.08
        radius = ring_space / 2 - stroke / 2

        pieces: list[Element] = [
            self._tile(width, height, "afterglow.tile"),
            Circle(
                radius,
                pos=center,
                fill_opacity=0,
                stroke_color="afterglow.track",
                stroke_width=stroke,
            ),
        ]
        if percent > 0:
            arc = Arc(
                radius,
                90,
                -3.6 * percent,
                circle_center=center,
                stroke_width=stroke,
                stroke_cap="round",
            )
            arc.set_stroke_color(_sweep_paint(arc))
            pieces.append(arc)
        pieces += [
            Text(
                f"{percent:g}%",
                font=config.get("afterglow.number.font"),
                fontsize=radius * 0.62 / _PT_TO_CM,
                weight=config.get("afterglow.number.fontweight"),
                fill_color="afterglow.text",
                pos=center,
                anchor="center",
            ),
        ]
        if beside:
            label_x = pad + ring_space + 0.35
            pieces.append(
                Text(
                    label,
                    fontsize=label_fontsize,
                    fill_color="afterglow.text_muted",
                    max_width=width - label_x - pad,
                    line_gap=0.17,
                    pos=(label_x, -height / 2),
                    anchor="center-left",
                )
            )
        else:
            pieces.append(
                Text(
                    label,
                    fontsize=label_fontsize,
                    fill_color="afterglow.text_muted",
                    max_width=width - 2 * pad,
                    text_align="center",
                    line_gap=0.17,
                    pos=(width / 2, -height + pad),
                    anchor="bottom-center",
                )
            )
        return self._stack_in_region(Group(pieces), target_region)

    def price_card(
        self,
        plan: str,
        price: str,
        features: list[str],
        region: str = "active",
        *,
        period: str | None = None,
        featured: bool = False,
        badge: str | None = None,
        height: float | None = None,
    ) -> Group:
        """Add a price card filling the region: the ``plan`` name, the
        ``price`` and its ``period``, and one line per entry of ``features``.

        A ``featured`` card takes the full height of the region in the break
        slides' gradient; a plain one sits inside it, dark. The texts of every
        card start at the same height.
        ``badge`` puts a small pill in the band over the plan name. The card
        spans the region's width; ``height`` (cm) defaults to the region's
        height.
        """
        target_region = self.resolve_region(region)
        width = target_region.width - self.content_indent
        height = target_region.height if height is None else height
        pad = self.tile_padding + 0.05
        inset = 0.0 if featured else self.price_card_inset
        if featured:
            fill = Gradient.linear("afterglow.amber", "afterglow.ember", angle=90)
            ink, muted, marker = (
                "afterglow.break_text",
                "afterglow.break_text",
                "afterglow.break_text",
            )
        else:
            fill, ink, muted, marker = (
                "afterglow.tile",
                "afterglow.text",
                "afterglow.text_muted",
                "afterglow.ember",
            )
        inner_width = width - 2 * pad

        stack: list[Element] = [
            self._tag(plan, color=ink if featured else "afterglow.amber"),
            VSpace(0.45),
            Text(
                price,
                font=config.get("afterglow.number.font"),
                fontsize=_number_fontsize(price, inner_width),
                weight=config.get("afterglow.number.fontweight"),
                fill_color=ink,
                max_width=inner_width,
            ),
        ]
        if period:
            stack.append(
                Text(period, fontsize=9, fill_color=muted, max_width=inner_width)
            )
        stack += [
            VSpace(0.4),
            Line(
                (0, 0),
                (inner_width, 0),
                stroke_color=muted,
                stroke_width=0.01,
                stroke_opacity=0.5,
            ),
            VSpace(0.35),
            Text(
                "\\\n".join(
                    f'[+][color="{marker}", weight=600]  {feature}'
                    for feature in features
                ),
                fontsize=config.get("afterglow.label.fontsize"),
                fill_color=ink,
                max_width=inner_width,
                line_gap=0.22,
            ),
        ]
        top = -self.price_card_inset - pad - 0.05
        pieces: list[Element] = [
            Rectangle(width, height, fill_opacity=0, pos=(0, 0), anchor="top-left"),
            Rectangle(
                width,
                height - 2 * inset,
                corner_radius=self.tile_radius,
                fill_color=fill,
                pos=(0, -inset),
                anchor="top-left",
            ),
        ]
        if badge:
            fontsize = config.get("afterglow.tag.fontsize") * 0.9
            pill_height = fontsize * _PT_TO_CM + 0.24
            pill_width = (
                len(badge) * (_MONO_ADVANCE + 0.08) * fontsize * _PT_TO_CM + 0.36
            )
            pill_center = (pad + pill_width / 2, (top - inset) / 2)
            pieces += [
                Rectangle(
                    pill_width,
                    pill_height,
                    corner_radius=pill_height / 2,
                    fill_color="afterglow.break_text"
                    if featured
                    else "afterglow.ember",
                    pos=pill_center,
                ),
                Text(
                    badge,
                    case="upper",
                    font=config.get("afterglow.tag.font"),
                    fontsize=fontsize,
                    weight=500,
                    letter_spacing=0.08,
                    fill_color="afterglow.amber"
                    if featured
                    else "afterglow.break_text",
                    pos=pill_center,
                    anchor="center",
                ),
            ]
        arrange(stack, pos=(pad, top), anchor="top-left", gap=0.15)
        pieces += stack
        return self._stack_in_region(Group(pieces), target_region)

    def bar_chart(
        self,
        values: list[float],
        labels: list[str],
        region: str = "active",
        *,
        highlight: int | None = -1,
        callout: str | None = None,
        height: float | None = None,
    ) -> Group:
        """Add a bar chart filling the region: one bar per entry of
        ``values``, each over its entry of ``labels``.

        ``highlight`` is the index of the lit bar (the last one by default,
        ``None`` for none); ``callout`` labels it in a box pinned above it. The
        chart spans the region's width; ``height`` (cm) defaults to the
        region's height.
        """
        if len(values) != len(labels):
            raise ValueError(
                f"bar chart: {len(values)} values and {len(labels)} labels; "
                "give one label per value"
            )
        if highlight is not None and not -len(values) <= highlight < len(values):
            raise ValueError(
                f"bar chart: highlight={highlight} is not the index of one of the "
                f"{len(values)} bars"
            )
        if callout is not None and highlight is None:
            raise ValueError(
                "bar chart: a callout labels the highlighted bar; set highlight"
            )
        target_region = self.resolve_region(region)
        width = target_region.width - self.content_indent
        height = target_region.height if height is None else height
        lit = None if highlight is None else highlight % len(values)

        base_y = -height + 0.55
        top_y = -0.1
        pieces: list[Element] = [
            Rectangle(width, height, fill_opacity=0, pos=(0, 0), anchor="top-left")
        ]
        if callout is not None:
            callout_text = Text(
                callout, fontsize=10, weight=500, fill_color="afterglow.text"
            )
            measure_all([callout_text])
            box_width = callout_text.get_width() + 0.6
            box_height = callout_text.get_height() + 0.5
            top_y = -box_height - 0.5

        slot = width / len(values)
        bar_width = slot * 0.56
        peak = max(values)
        for rung in range(1, 5):
            y = base_y + (top_y - base_y) * rung / 4
            pieces.append(
                Line(
                    (0, y),
                    (width, y),
                    stroke_color="afterglow.rule",
                    stroke_width=0.012,
                )
            )
        pieces.append(
            Line(
                (0, base_y),
                (width, base_y),
                stroke_color="afterglow.track",
                stroke_width=0.015,
            )
        )
        for i, (value, label) in enumerate(zip(values, labels)):
            x = slot * (i + 0.5)
            bar_height = max((top_y - base_y) * value / peak, 0.02)
            pieces.append(
                Rectangle(
                    bar_width,
                    bar_height,
                    corner_radius={"top-left": 0.05, "top-right": 0.05},
                    fill_color=(
                        Gradient.linear("afterglow.amber", "afterglow.ember", angle=90)
                        if i == lit
                        else "afterglow.track"
                    ),
                    pos=(x, base_y),
                    anchor="bottom-center",
                )
            )
            pieces.append(
                self._tag(
                    label,
                    (x, -height + 0.05),
                    "bottom-center",
                    "afterglow.text" if i == lit else "afterglow.text_muted",
                )
            )

        if callout is not None:
            x = slot * (lit + 0.5)
            bar_top = base_y + (top_y - base_y) * values[lit] / peak
            box_x = min(max(x, box_width / 2), width - box_width / 2)
            box_bottom = top_y + 0.4
            pieces += [
                Line(
                    (x, bar_top + 0.12),
                    (x, box_bottom),
                    stroke_color="afterglow.text_muted",
                    stroke_width=0.012,
                ),
                Circle(0.05, pos=(x, bar_top + 0.12), fill_color="afterglow.text"),
                Rectangle(
                    box_width,
                    box_height,
                    corner_radius=0.08,
                    fill_color="afterglow.tile",
                    stroke_color="afterglow.track",
                    stroke_width=0.015,
                    pos=(box_x, box_bottom),
                    anchor="bottom-center",
                ),
                callout_text.move_to((box_x, box_bottom + box_height / 2)),
            ]
        return self._stack_in_region(Group(pieces), target_region)

    def _tile(self, width: float, height: float, fill: str | Gradient) -> Rectangle:
        """Return a tile's rounded background, its top-left corner at the origin."""
        return Rectangle(
            width,
            height,
            corner_radius=self.tile_radius,
            fill_color=fill,
            pos=(0, 0),
            anchor="top-left",
        )

    @staticmethod
    def _tile_paint(style: str) -> tuple[str | Gradient, str, str]:
        """Return the fill of a tile of ``style`` and the colours of the text
        at its top and at its bottom.
        """
        match style:
            case "dark":
                return "afterglow.tile", "afterglow.text", "afterglow.text_muted"
            case "fade":
                return (
                    Gradient.linear(
                        ("afterglow.ember", 0.0),
                        ("afterglow.oxblood", 0.55),
                        ("afterglow.tile", 1.0),
                        angle=90,
                    ),
                    "afterglow.break_text",
                    "afterglow.text",
                )
            case "glow":
                return (
                    Gradient.linear("afterglow.amber", "afterglow.ember", angle=90),
                    "afterglow.break_text",
                    "afterglow.break_text",
                )
        raise ValueError(
            f"{style!r} is not a tile style; use one of {', '.join(_TILE_STYLES)}"
        )

    def _stack_in_region(self, members: Group, target_region: Region) -> Group:
        """Add ``members`` to the slide and to the stack of ``target_region``."""
        members.indent = self.content_indent
        self.current_slide.add(members)
        target_region.add(members)
        return members
