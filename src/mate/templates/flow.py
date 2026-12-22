"""Flow template: Light page with a line that turns into a wave.

A light page framed by two hairlines and a deep green edge. The horizontal
hairline is straight beside the text and swings wider and faster towards the
right edge. The cover and the section slides share one composition, with the
page and the green exchanged.
Directives: ``section:`` (with ``subtitle:`` as its lead) opens an uncounted
section slide.
Colours: full palette, ``accent1``, ``accent2`` + ``flow.*`` (paper, ink,
title, rule, wave, rule_on_ink, wave_on_ink).
Fonts: Young Serif for titles, Atkinson Hyperlegible for the rest.
Footer: the page number, in the corner the two hairlines close.
Defines: ``background``, ``add_cover``, ``add_footer``, ``on_directive``.
"""

from __future__ import annotations

import functools
import math

import numpy as np

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.directive import Directive
from ..core.gradient import Gradient
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.shapes import CubicTo, Curve, Line, MoveTo, Rectangle
from ..elements.text import Text


def _lines(value: str | list | None) -> list[str]:
    """Return a cover or directive value as its list of lines: none, the one
    string, or one line per item of a list."""
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value]
    return [str(value)]


class PresentationTemplate(PresentationTemplateBase):
    frame_inset = 0.65  # distance of the vertical hairline from the left edge
    strip_width = 0.3  # green strip down the right edge of a content slide
    band_height = 0.85  # green band of the cover, paper band of a section slide
    hairline_width = 0.018
    wave_width = 0.022
    wave_chirp = 1.9  # wavelength at the start of the wave over the one at its end
    cover_rule_y = -1.0  # height of the wave on the cover and on section slides
    foot_rule_y = -3.9  # height of the wave on content slides
    cover_text_x = -6.6  # left edge of the text on the cover and on section slides
    fonts = ["Atkinson Hyperlegible", "Young Serif"]
    directive_properties = {
        "section": "an uncounted section slide, with 'subtitle:' as its lead line",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#1f1f1f",
                "darkest_gray": "#2d2d2b",
                "darker_gray": "#3b3b39",
                "dark_gray": "#62625e",
                "gray": "#a3a29c",
                "lighter_gray": "#dddbd4",
                "lightest_gray": "#e9e7e1",
                "white": "#fbfaf7",
                "red": "#b5563a",
                "orange": "#b07d28",
                "yellow": "#c18a2d",
                "green": "#4a784f",
                "aqua": "#2f6f73",
                "blue": "#3f6386",
                "purple": "#7d5573",
                "accent1": "#b5563a",
                "accent2": "#c18a2d",
                "flow.paper": "#f6f5f1",
                "flow.ink": "#2f5a43",
                "flow.title": "#1f1f1f",
                "flow.rule": "#1f1f1f",
                "flow.wave": "#59885e",
                "flow.rule_on_ink": "#e3e1dc",
                "flow.wave_on_ink": "#8fc495",
            }
        )

        serif = "Young Serif"
        sans = "Atkinson Hyperlegible"
        config.set_multiple(
            {
                "region.content.arrange_gap": 0.29,
                "text.font": sans,
                "text.fontsize": 11.0,
                "text.line_gap": 0.17,
                "title.font": serif,
                "title.fontweight": "regular",
                "title.fontsize": 19.0,
                "title.color": "flow.title",
                "subtitle.font": sans,
                "subtitle.fontsize": 10.5,
                "subtitle.color": "dark_gray",
                "h3.font": sans,
                "h3.fontsize": 12.5,
                "h3.color": "flow.ink",
                "h4.font": sans,
                "h4.fontsize": 11.0,
                "h4.color": "flow.ink",
                "h5.font": sans,
                "h5.fontsize": 10.0,
                "h5.color": "flow.ink",
                "h6.font": sans,
                "h6.fontsize": 10.0,
                "h6.color": "flow.ink",
                "cover.title.font": serif,
                "cover.title.fontweight": "regular",
                "cover.title.fontsize": 30.0,
                "cover.title.color": "flow.title",
                "cover.subtitle.font": sans,
                "cover.subtitle.fontsize": 12.0,
                "cover.subtitle.color": "dark_gray",
                "cover.author.font": sans,
                "cover.author.fontsize": 10.5,
                "cover.author.color": "flow.title",
                "math.font": "New Computer Modern Math",
                "math.fontsize": 11.0,
                "table.fontsize": 10.0,
                "table.header_color": "flow.ink",
                "table.rule_color": "flow.ink",
                "table.outer_rule_width": 0.03,
                "table.inner_rule_width": 0.012,
                "table.padding_y": 0.16,
                "code.fontsize": 8.5,
                "code.inline.color": "green",
                "code.theme": {
                    **config.get("code.theme"),
                    "keyword": {"color": "red"},
                    "function": {"color": "aqua"},
                },
                "list.bullet.symbols": ["square", "dash", "square"],
                "footer.font": sans,
                "footer.fontweight": "bold",
                "footer.fontsize": 7.5,
                "footer.color": "flow.title",
            }
        )

        self._slide_kind = "content"

    def setup_layout(self) -> None:
        # Clear the left hairline and the right strip, and open a gap between
        # the title and the content.
        self.layout.get("title").adjust_borders(
            left=-0.4, right=-0.15, top=-0.3, bottom=-0.62
        )
        self.layout.get("content").adjust_borders(
            left=-0.4, right=-0.15, top=0.3, bottom=-0.25
        )

    # --- Section ------------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Build a section slide, then run the base directive handling."""
        section = directive.get("section")
        if section is not None:
            self._section_slide(str(section), directive.get("subtitle"))
        super().on_directive(directive)

    def _section_slide(self, title: str, lead: str | list | None) -> None:
        """Build the section slide: the title over the wave and the lead under
        it, one line per item of a list. The title shrinks to the room between
        the band and the wave."""
        self._slide_kind = "section"
        self.new_slide(counted=False)
        title_bottom = self.cover_rule_y + 0.85
        title_el = self._display_title(title, "flow.paper")
        self.fit_text_height(
            [title_el],
            config.slide_height / 2 - self.band_height - 0.45 - title_bottom,
        )
        arrange(
            [title_el],
            pos=(self.cover_text_x, title_bottom),
            anchor="bottom-left",
        )
        lead_els = [
            Text(line, fill_color="flow.paper", max_width=config.slide_width / 2)
            for line in _lines(lead)
        ]
        if lead_els:
            arrange(
                lead_els,
                pos=(self.cover_text_x, self.cover_rule_y - 0.6),
                anchor="top-left",
                gap=0.22,
            )
        self.current_slide.add(Group(children=[title_el, *lead_els]))
        self.end_slide()
        self._slide_kind = "content"

    def _display_title(self, title: str, color: str) -> Text:
        """Return the large title of a cover or a section slide."""
        return Text(
            title,
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            fill_color=color,
            line_gap=0.3,
            max_width=config.slide_width * 0.8,
        )

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return the backdrop of the current kind of slide."""
        kind = "cover" if self.current_slide.is_cover else self._slide_kind
        return self._backdrop(kind)

    @functools.cache
    def _backdrop(self, kind: str) -> Group:
        """Return a slide backdrop: the page, the two hairlines with the wave
        the horizontal one turns into, and the band or strip of ``kind``."""
        W, H = config.slide_width, config.slide_height
        group = Group(anchor="top-left")

        if kind == "content":
            rule_x = -W / 2 + self.frame_inset
            group.add(self._block(-W / 2, W / 2, -H / 2, H / 2, "flow.paper"))
            group.add(self._hairline(rule_x, H / 2, -H / 2, "flow.rule"))
            self._add_wave(
                group, self.foot_rule_y, 1.0, 0.34, 2.6, "flow.rule", "flow.wave"
            )
            group.add(
                self._block(W / 2 - self.strip_width, W / 2, -H / 2, H / 2, "flow.ink")
            )
            return group

        rule_x = W / 2 - 0.75
        if kind == "cover":
            page, band = "flow.paper", "flow.ink"
            rule, wave, band_rule = "flow.rule", "flow.wave", "flow.rule_on_ink"
            band_bottom, band_top = -H / 2, -H / 2 + self.band_height
        else:
            page, band = "flow.ink", "flow.paper"
            rule, wave, band_rule = "flow.rule_on_ink", "flow.wave_on_ink", "flow.rule"
            band_bottom, band_top = H / 2 - self.band_height, H / 2
        group.add(self._block(-W / 2, W / 2, -H / 2, H / 2, page))
        self._add_wave(group, self.cover_rule_y, -1.0, 1.05, 4.4, rule, wave)
        group.add(self._hairline(rule_x, H / 2, -H / 2, rule))
        group.add(self._block(-W / 2, W / 2, band_bottom, band_top, band))
        group.add(self._hairline(rule_x, band_top, band_bottom, band_rule))
        return group

    def _block(
        self, left: float, right: float, bottom: float, top: float, color: str
    ) -> Rectangle:
        """Return a filled rectangle between the four edges."""
        return Rectangle(
            right - left,
            top - bottom,
            pos=(left, top),
            anchor="top-left",
            fill_color=color,
        )

    def _hairline(self, x: float, top: float, bottom: float, color: str) -> Line:
        """Return a vertical hairline of the frame."""
        return Line(
            (x, top), (x, bottom), stroke_color=color, stroke_width=self.hairline_width
        )

    def _add_wave(
        self,
        group: Group,
        rule_y: float,
        start: float,
        height: float,
        wavelength: float,
        rule_color: str,
        wave_color: str,
    ) -> None:
        """Add to ``group`` a rule across the slide that oscillates past ``start``.

        The swing grows from zero to ``height`` at the right edge. The
        wavelength starts at ``wavelength`` and ends ``wave_chirp`` times
        shorter, and the color runs from ``rule_color`` to ``wave_color``. The
        curve is a chain of cubic segments with the exact slope at each joint.
        """
        W = config.slide_width
        end = W / 2 + 0.2  # past the edge, where the page cuts the line
        span = end - start
        turns = span / wavelength
        chirp = self.wave_chirp - 1

        x = np.linspace(start, end, 6 * math.ceil(turns * self.wave_chirp) + 8)
        s = (x - start) / span
        phase = 2 * np.pi * turns * (s + chirp * s**2 / 2)
        phase_slope = 2 * np.pi * turns * (1 + chirp * s) / span
        swing = height * s**1.5
        swing_slope = 1.5 * height * s**0.5 / span
        y = rule_y + swing * np.sin(phase)
        slope = swing_slope * np.sin(phase) + swing * phase_slope * np.cos(phase)

        reach = (x[1] - x[0]) / 3
        path = [MoveTo((x[0], y[0]))]
        for i in range(len(x) - 1):
            path.append(
                CubicTo(
                    (x[i] + reach, y[i] + reach * slope[i]),
                    (x[i + 1] - reach, y[i + 1] - reach * slope[i + 1]),
                    (x[i + 1], y[i + 1]),
                )
            )
        group.add(
            Line(
                (-W / 2, rule_y),
                (start, rule_y),
                stroke_color=rule_color,
                stroke_width=self.wave_width,
            )
        )
        group.add(
            Curve(
                path,
                stroke_color=Gradient.linear(
                    (rule_color, 0.0), (wave_color, 0.45), (wave_color, 1.0)
                ),
                stroke_width=self.wave_width,
            )
        )

    # --- Footer -------------------------------------------------------------
    def add_footer(self, show_total: bool = False) -> Group:
        """Build the footer: the page number centred in the bottom-left corner,
        between the two hairlines and the slide edges."""
        members = super().add_footer(show_total)
        W, H = config.slide_width, config.slide_height
        number = members.children[0]
        number.set_anchor("center")
        number.move_to(
            (-W / 2 + self.frame_inset / 2, (self.foot_rule_y - H / 2) / 2)
        )
        return members

    # --- Cover --------------------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the title and subtitle over the wave, shrunk
        together when they outgrow the space above it, the authors and the date
        under it, and the logos in the bottom-right corner.

        ``subtitle``, ``author`` and ``date`` each take one line per item of a
        list.
        """
        W, H = config.slide_width, config.slide_height
        left_x, rule_y = self.cover_text_x, self.cover_rule_y

        def role_texts(key: str, role: str, color: str) -> list[Text]:
            return [
                Text(
                    line,
                    font=config.get(f"{role}.font"),
                    fontsize=config.get(f"{role}.fontsize"),
                    weight=config.get(f"{role}.fontweight"),
                    fill_color=color,
                    max_width=W * 0.58,
                )
                for line in _lines(props.get(key))
            ]

        title_el = self._display_title(title, config.get("cover.title.color"))
        subtitle_els = role_texts(
            "subtitle", "cover.subtitle", config.get("cover.subtitle.color")
        )
        heading = [title_el, *subtitle_els]
        gap = 0.45
        bottom = rule_y + (0.55 if subtitle_els else 0.85)
        self.fit_text_height(heading, H / 2 - 0.55 - bottom - gap * len(subtitle_els))
        arrange(heading, pos=(left_x, bottom), anchor="bottom-left", gap=gap)

        meta = role_texts("author", "cover.author", config.get("cover.author.color"))
        meta += role_texts("date", "cover.author", "dark_gray")
        if meta:
            arrange(meta, pos=(left_x, rule_y - 0.6), anchor="top-left", gap=0.22)

        members = Group(children=[*heading, *meta])
        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices(
                (left_x, rule_y - 0.6),
                (W / 2 - 1.35, -H / 2 + self.band_height + 0.45),
            )
            for logo in self.cover_logos(logos, frame):
                members.add(logo)
        self.current_slide.add(members)
        return members
