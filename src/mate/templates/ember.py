"""Ember template: Almost black page, large thin serif titles and yellow details.

Large light serif titles set flush left, a small sans for labels and body, and
one saffron accent for the numerals, the bullets, the section mark, the table
header and the badge. The body starts under the title the slide carries; a
title taller than three lines is set smaller.

Colours: base palette re-tinted for a dark page + ``ember.*`` (ground, paper,
ink, muted, rule, accent).
Config: ``ember.label_fontsize``, ``ember.agenda_fontsize``,
``ember.footnote_fontsize``, ``ember.badge_radius``, ``ember.badge_points``;
``table.*`` styles tables.
Directives: ``section`` (persistent: the running label at the top left of
every later slide; ``None`` clears it), ``agenda`` (a list of items: opens an
uncounted agenda slide with accent numerals), ``numeral`` (on a cover: draws it
as a section divider with the accent numeral beside the title).
Fonts: Newsreader 72pt for titles, Schibsted Grotesk for the rest.
Footer: the page number in small muted sans.
Defines: ``background``, ``on_slide_start``, ``add_cover``, ``add_title``,
the ``badge`` command (a :class:`Badge` dropped over the slide) and the
``footnote`` command (a source line at the bottom left).
"""

from __future__ import annotations

import functools
import math

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.directive import Directive
from ..core.drawable import Drawable
from ..core.element import Element, measure_all
from ..core.template import PresentationTemplateBase
from ..core.vec import VecLike
from ..elements.group import Group
from ..elements.shapes import Line, Polygon, Rectangle
from ..elements.spacing import VSpace
from ..elements.text import Text

_SERIF = "Newsreader 72pt"
_SANS = "Schibsted Grotesk"
_PT = 2.54 / 72  # one point in cm


def _star_points(
    center: VecLike, outer: float, inner: float, points: int
) -> list[tuple[float, float]]:
    """Return the vertices of a star with ``points`` tips, one tip pointing up."""
    cx, cy = center
    vertices = []
    for k in range(2 * points):
        radius = outer if k % 2 == 0 else inner
        theta = math.pi / 2 + k * math.pi / points
        vertices.append((cx + radius * math.cos(theta), cy + radius * math.sin(theta)))
    return vertices


def _bullet_accent_star(size: float, color: str) -> Drawable:
    # An eight-pointed star in ``ember.accent``, whatever the item's colour.
    return Polygon(
        _star_points((0, 0), size / 2, size / 4, 8), fill_color="ember.accent"
    )


class Badge(Group):
    """A many-pointed star in the accent colour with a word set inside it.

    The word is set in the title font, bold italic, at the size that fills the
    star's inner circle. ``kicker`` is a small line set above the word.

    Parameters
    ----------
    text : str
        The word set inside the star.
    kicker : str or None, optional
        A short line above the word, in the title font, light italic.
    pos : VecLike, optional
        Centre of the star. The slide centre by default.
    radius : float or None, optional
        Radius of the star's tips in cm. ``None`` reads ``ember.badge_radius``.
    points : int or None, optional
        Number of tips. ``None`` reads ``ember.badge_points``.
    z_order, id
        See :class:`~mate.core.element.Element`. ``z_order`` defaults to 10,
        above the slide's content.
    """

    def __init__(
        self,
        text: str,
        *,
        kicker: str | None = None,
        pos: VecLike = (0.0, 0.0),
        radius: float | None = None,
        points: int | None = None,
        z_order: float | None = 10,
        id=None,
    ) -> None:
        super().__init__(z_order=z_order, id=id)
        radius = config.get("ember.badge_radius") if radius is None else radius
        points = config.get("ember.badge_points") if points is None else points
        inner = radius * 0.86
        cx, cy = pos
        self.add(
            Polygon(
                _star_points((cx, cy), radius, inner, points),
                fill_color="ember.accent",
            )
        )

        # The word is sized from one measurement at a probe size: it spans
        # most of the inner circle's width, and its capitals at most half of
        # its height.
        probe_size = 100.0
        probe = Text(text, font=_SERIF, fontsize=probe_size, weight=800, style="italic")
        measure_all([probe])
        scale = min(
            1.3 * inner / probe.get_width(),
            (0.62 if kicker is None else 0.5) * inner / probe.get_height(),
        )
        word_height = probe.get_height() * scale
        word_y = cy if kicker is None else cy - 0.14 * inner
        self.add(
            Text(
                text,
                font=_SERIF,
                fontsize=probe_size * scale,
                weight=800,
                style="italic",
                fill_color="ember.ground",
                pos=(cx, word_y),
            )
        )
        if kicker is not None:
            self.add(
                Text(
                    kicker,
                    font=_SERIF,
                    fontsize=0.3 * inner / _PT,
                    weight=300,
                    style="italic",
                    fill_color="ember.ground",
                    pos=(cx, word_y + word_height / 2 + 0.16 * inner),
                    anchor="bottom-center",
                )
            )


class PresentationTemplate(PresentationTemplateBase):
    margin = 1.2  # left and right margin of the title and the cover
    content_right_inset = 1.9  # distance of the body's right edge from the slide edge
    label_y = 0.5  # depth of the running label's centre below the top edge
    title_top = 1.3  # depth of the title region's top below the top edge
    subtitle_drop = 0.15  # added to the title's line gap above the subtitle
    title_gap = 0.65  # space between the title region and the body
    body_bottom = 1.0  # height of the body's bottom edge above the bottom edge
    baseline = 0.42  # height of the footnote and page-number baseline
    fonts = ["Newsreader 72pt", "Schibsted Grotesk"]
    directive_properties = {
        "section": "the running section, a label at the top left of every later "
        "slide; None clears it",
        "agenda": "a list of items; builds an agenda slide with the items numbered",
        "numeral": "a number beside the title of a cover, which makes it a section "
        "slide",
    }

    commands = {
        "badge": "a star badge with a text inside it, over the slide",
        "footnote": "a source line at the bottom left of the slide",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#17120f",
                "darkest_gray": "#241d19",
                "darker_gray": "#3a312a",
                "dark_gray": "#6e6358",
                "gray": "#a39788",
                "lighter_gray": "#cbc1b3",
                "lightest_gray": "#e0d7ca",
                "white": "#f3ece0",
                "red": "#e0816a",
                "orange": "#e59a5b",
                "yellow": "#e8c36f",
                "green": "#a3b47c",
                "aqua": "#86b3a5",
                "blue": "#93a8c6",
                "purple": "#b99cc0",
                "ember.ground": "#211b17",
                "ember.paper": "#f1e9dc",
                "ember.ink": "#d9cfc1",
                "ember.muted": "#968a7b",
                "ember.rule": "#3d342d",
                "ember.accent": "#eab04a",
            }
        )

        config.set_multiple(
            {
                "text.font": _SANS,
                "text.fontsize": 12.0,
                "text.color": "ember.ink",
                "text.line_gap": 0.2,
                "title.font": _SERIF,
                "title.fontweight": 300,
                "title.fontsize": 26.0,
                "title.color": "ember.paper",
                "subtitle.font": _SANS,
                "subtitle.fontsize": 12.0,
                "subtitle.color": "ember.muted",
                "h3.font": _SERIF,
                "h3.fontweight": 300,
                "h3.fontsize": 17.0,
                "h3.color": "ember.paper",
                "h4.font": _SERIF,
                "h4.fontweight": "regular",
                "h4.fontsize": 14.0,
                "h4.color": "ember.paper",
                "h5.font": _SANS,
                "h5.fontweight": 500,
                "h5.fontsize": 11.0,
                "h5.color": "ember.paper",
                "h6.font": _SANS,
                "h6.fontweight": 500,
                "h6.fontsize": 10.0,
                "h6.color": "ember.muted",
                "cover.title.font": _SERIF,
                "cover.title.fontweight": 300,
                "cover.title.fontsize": 44.0,
                "cover.title.color": "ember.paper",
                "cover.subtitle.font": _SANS,
                "cover.subtitle.fontsize": 12.0,
                "cover.subtitle.color": "ember.muted",
                "cover.author.font": _SANS,
                "cover.author.fontsize": 8.0,
                "cover.author.color": "ember.muted",
                "math.color": "ember.ink",
                "table.font": _SANS,
                "table.fontsize": 11.0,
                "table.color": "ember.ink",
                "table.header_fontweight": 500,
                "table.header_color": "ember.accent",
                "table.rules": "rows",
                "table.rule_color": "ember.rule",
                "table.outer_rule_width": 0.02,
                "table.inner_rule_width": 0.012,
                "table.padding_x": 0.25,
                "table.padding_y": 0.15,
                "region.content.arrange_gap": 0.38,
                "list.bullet.symbols": ["accent_star", "dash", "circle_outline"],
                "list.bullet.gap": 0.25,
                "footer.font": _SANS,
                "footer.fontsize": 8.0,
                "footer.color": "ember.muted",
                "ember.label_fontsize": 9.0,
                "ember.agenda_fontsize": 26.0,
                "ember.footnote_fontsize": 8.0,
                "ember.badge_radius": 2.6,
                "ember.badge_points": 20,
            }
        )

        self.bullet_symbols["accent_star"] = _bullet_accent_star
        self._section: str | None = None

    def setup_layout(self) -> None:
        W, H = config.slide_width, config.slide_height
        left = -W / 2 + self.margin
        right = W / 2 - self.margin
        title_top = H / 2 - self.title_top
        body_right = W / 2 - self.content_right_inset
        baseline = -H / 2 + self.baseline

        self._fit(
            self.layout.get("title"),
            left,
            title_top,
            right,
            title_top - self._title_room_height(),
        )
        self.layout.get("title").set_anchor_default("top-left").set_arrange_gap(
            self._title_line_gap() + self.subtitle_drop
        )
        footer_cap = 0.7 * config.get("footer.fontsize") * _PT
        self._fit(
            self.layout.get("footer"), left, baseline + footer_cap, right, baseline
        )
        self.layout.add(
            "footnote",
            Region.from_vertices(
                (left, -H / 2 + self.body_bottom),
                (body_right, baseline),
                anchor="bottom-left",
                arrange_gap=0.12,
            ),
        )

    def on_slide_start(self) -> None:
        """Start the body at the top of the title region; :meth:`add_title`
        moves its top under the title the slide carries.
        """
        self._set_body_top(config.slide_height / 2 - self.title_top)

    def _set_body_top(self, top: float) -> None:
        """Give the ``content`` region its top edge at ``top``, between the
        margins, down to the body's bottom edge.
        """
        W, H = config.slide_width, config.slide_height
        self._fit(
            self.layout.get("content"),
            -W / 2 + self.margin,
            top,
            W / 2 - self.content_right_inset,
            -H / 2 + self.body_bottom,
        )

    @staticmethod
    def _fit(
        region: Region, left: float, top: float, right: float, bottom: float
    ) -> None:
        """Move and resize ``region`` onto the box between the four edges."""
        region.set_center(((left + right) / 2, (top + bottom) / 2))
        region.set_width(right - left)
        region.set_height(top - bottom)

    def _title_room_height(self) -> float:
        """Return the height of the ``title`` region: three lines of the title
        and one of the subtitle, in cm.
        """
        title_cap = 0.72 * config.get("title.fontsize") * _PT
        subtitle_cap = 0.7 * config.get("subtitle.fontsize") * _PT
        return (
            3 * title_cap
            + 3 * self._title_line_gap()
            + self.subtitle_drop
            + subtitle_cap
        )

    def _title_line_gap(self) -> float:
        return 0.3 * config.get("title.fontsize") * _PT

    # --- Directives ---------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Record the running section, build an agenda slide, then run the
        base directive handling.
        """
        if "section" in directive.props:
            section = directive.get("section")
            self._section = None if section is None else str(section)
        agenda = directive.get("agenda")
        if agenda is not None:
            if not isinstance(agenda, (list, tuple)) or not agenda:
                raise ValueError(
                    "the 'agenda' directive property takes a non-empty list of "
                    f'items, as in agenda: ["First", "Second"]; got {agenda!r}'
                )
            self.new_slide(counted=False)
            self._add_agenda([str(item) for item in agenda])
            self.end_slide()
        super().on_directive(directive)

    def _add_agenda(self, items: list[str]) -> Group:
        """Add the agenda: each item in the title font beside its accent
        numeral, set smaller as a whole when the list is taller than the page
        below the label.
        """
        W, H = config.slide_width, config.slide_height
        left = -W / 2 + self.margin
        size = config.get("ember.agenda_fontsize")
        size_cm = size * _PT
        line_x = left + 0.52 * size_cm * len(str(len(items))) + 0.42 * size_cm
        gap = 0.55 * size_cm
        top = H / 2 - self.title_top
        bottom = -H / 2 + self.body_bottom

        lines = [
            Text(
                item,
                font=config.get("title.font"),
                fontsize=size,
                weight=config.get("title.fontweight"),
                fill_color=config.get("title.color"),
                max_width=W / 2 - self.margin - line_x,
                line_gap=0.3 * size_cm,
                pos=(line_x, 0),
                anchor="top-left",
            )
            for item in items
        ]
        scale = self.fit_text_height(lines, top - bottom - gap * (len(items) - 1))
        rows = []
        for number, line in enumerate(lines, start=1):
            numeral = Text(
                str(number),
                font=config.get("title.font"),
                fontsize=size * scale,
                weight=config.get("title.fontweight"),
                fill_color="ember.accent",
                pos=(line_x - 0.42 * size_cm * scale, 0),
                anchor="top-right",
            )
            rows.append(Group([numeral, line]))

        arrange(rows, pos=(left, (top + bottom) / 2), anchor="center-left", gap=gap)
        members = Group(rows)
        self.current_slide.add(members)
        return members

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return a copy of the backdrop of the current kind of slide."""
        section = None if self.current_slide.is_cover else self._section
        return self._backdrop(section).copy()

    @functools.cache
    def _backdrop(self, section: str | None) -> Group:
        """Return a slide backdrop: the ground, and the running label when any."""
        W, H = config.slide_width, config.slide_height
        group = Group(anchor="top-left")
        group.add(Rectangle(W, H, fill_color="ember.ground"))
        if section:
            mark_x = -W / 2 + self.margin
            label_y = H / 2 - self.label_y
            mark_radius = 0.13
            group.add(
                Polygon(
                    _star_points(
                        (mark_x + mark_radius, label_y),
                        mark_radius,
                        mark_radius * 0.5,
                        8,
                    ),
                    fill_color="ember.accent",
                )
            )
            group.add(
                Text(
                    section,
                    font=config.get("text.font"),
                    fontsize=config.get("ember.label_fontsize"),
                    fill_color="ember.muted",
                    pos=(mark_x + 2 * mark_radius + 0.22, label_y),
                    anchor="center-left",
                )
            )
        return group

    # --- Cover --------------------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the title large and flush left, the subtitle under
        it, and the date and author running down the right edge.

        With a ``numeral`` the cover is a section divider: the numeral in the
        accent colour beside the title, set higher on the page. A title too
        tall for the page is set smaller. ``subtitle`` takes one line per item
        of a list; ``author`` and ``date`` join theirs with commas.
        """
        W, H = config.slide_width, config.slide_height
        left = -W / 2 + self.margin
        bottom = -H / 2 + 1.0
        numeral = props.get("numeral")
        title_size = config.get("cover.title.fontsize")
        title_kwargs = dict(
            font=config.get("cover.title.font"),
            fontsize=title_size,
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            line_gap=0.28 * title_size * _PT,
        )
        subtitle = props.get("subtitle") or []
        subtitles = [
            Text(
                line,
                font=config.get("cover.subtitle.font"),
                fontsize=config.get("cover.subtitle.fontsize"),
                weight=config.get("cover.subtitle.fontweight"),
                fill_color=config.get("cover.subtitle.color"),
                max_width=W * 0.58,
            )
            for line in ([subtitle] if isinstance(subtitle, str) else subtitle)
        ]
        title_gap = 0.45
        subtitle_gap = 0.15

        elements: list[Element] = []
        if numeral is not None:
            column = left + 0.6 * title_size * _PT * len(numeral)
            text_x = column + 0.45 * title_size * _PT
            top = 1.2
            title_el = Text(
                title, **title_kwargs, max_width=W / 2 - self.margin - text_x
            )
            frame_top, anchor, pos = top, "top-left", (text_x, top)
        else:
            elements.append(
                Polygon(
                    _star_points((left + 0.2, H / 2 - 1.0), 0.2, 0.1, 8),
                    fill_color="ember.accent",
                )
            )
            title_el = Text(title, **title_kwargs, max_width=W * 0.72)
            frame_top, anchor, pos = H / 2 - 1.6, "bottom-left", (left, bottom)

        measure_all(subtitles)
        room = frame_top - bottom - sum(el.get_height() for el in subtitles)
        if subtitles:
            room -= title_gap + subtitle_gap * (len(subtitles) - 1)
        scale = self.fit_text_height([title_el], room, 0.5)
        if numeral is not None:
            elements.append(
                Text(
                    numeral,
                    **{
                        **title_kwargs,
                        "fontsize": title_size * scale,
                        "fill_color": "ember.accent",
                    },
                    pos=(column, top),
                    anchor="top-right",
                )
            )
        stack: list[Element] = [title_el]
        for index, line in enumerate(subtitles):
            stack += [VSpace(title_gap if index == 0 else subtitle_gap), line]
        arrange(stack, pos=pos, anchor=anchor)
        elements += stack

        elements += self._cover_metadata(props.get("date"), props.get("author"))
        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices(
                (left, H / 2 - 0.8), (W / 2 - self.margin - 0.4, bottom)
            )
            elements += self.cover_logos(logos, frame)

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    def _cover_metadata(
        self, date: str | list[str] | None, author: str | list[str] | None
    ) -> list[Element]:
        """Return the date and the author set down the right edge, reading
        downward, the date from the top and the author from the bottom, with a
        hairline between them. A list joins its items with commas. A date and
        an author too long for one column are set in two.
        """
        W, H = config.slide_width, config.slide_height
        x = W / 2 - 0.7
        reach = H / 2 - 0.8
        pieces = []
        for value, y, anchor in (
            (date, reach, "top-right"),
            (author, -reach, "bottom-right"),
        ):
            if not value:
                continue
            text = Text(
                value if isinstance(value, str) else ", ".join(value),
                font=config.get("cover.author.font"),
                fontsize=config.get("cover.author.fontsize"),
                weight=config.get("cover.author.fontweight"),
                fill_color=config.get("cover.author.color"),
            )
            text.rotate(-90)
            text.set_anchor(anchor)
            text.move_to((x, y))
            pieces.append(text)
        if len(pieces) == 2:
            measure_all(pieces)
            date_bottom = pieces[0].get_bbox()[1] - pieces[0].get_height() / 2
            author_top = pieces[1].get_bbox()[1] + pieces[1].get_height() / 2
            gap = 0.5
            if date_bottom - author_top < gap:
                pieces[0].shift((-pieces[0].get_width() - 0.25, 0))
            elif date_bottom - author_top > 4 * gap:
                center_x = x - pieces[0].get_width() / 2
                pieces.append(
                    Line(
                        (center_x, date_bottom - gap),
                        (center_x, author_top + gap),
                        stroke_color="ember.rule",
                        stroke_width=0.015,
                    )
                )
        return pieces

    # --- Content title ------------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title: large light serif, flush left
        under the running label, with the subtitle under it. The body starts
        under the title the slide carries.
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
                line_gap=self._title_line_gap(),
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

        if title_region.elements:
            measure_all(title_region.elements)
            stack_height = sum(el.get_height() for el in title_region.elements)
            stack_height += title_region.arrange_gap * (len(title_region.elements) - 1)
            title_bottom = max(title_region.top.y - stack_height, title_region.bottom.y)
            self._set_body_top(title_bottom - self.title_gap)
        slide.add(members)
        return members

    # --- Commands -----------------------------------------------------------
    def badge(
        self,
        text: str,
        *,
        kicker: str | None = None,
        pos: VecLike = (0.0, 0.0),
        radius: float | None = None,
        id=None,
    ) -> Badge:
        """Drop a :class:`Badge` over the slide: a star in the accent colour
        with ``text`` inside it, centred on ``pos``, above the content.
        """
        el = Badge(text, kicker=kicker, pos=pos, radius=radius, id=id)
        self.current_slide.add(el)
        return el

    def footnote(self, text: str) -> Text:
        """Add a source line at the bottom left of the slide, in small muted
        sans. Several footnotes stack upward from the bottom.
        """
        return self.add_text(
            text,
            region="footnote",
            font=config.get("text.font"),
            fontsize=config.get("ember.footnote_fontsize"),
            fill_color="ember.muted",
            line_gap=0.12,
        )
