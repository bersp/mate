"""Asterisk template: Blue and cream pages with a grid and an orange asterisk.

Every slide hangs from a grid of ``asterisk.columns`` columns separated by
``asterisk.gutter``, across the ``content`` region's width. The grid shows as
ticks on the header rule and cross marks in the margins and gutters, and as
hairlines on covers and on slides that ask for them. A slide is light (paper
ground, deep ink) or deep (deep ground, paper ink); a cover is always deep. A
small asterisk in the mark colour is the one ornament. The title stacks in the
title band across every column but the last; a subtitle hangs in the last.

Colours: ``asterisk.*`` (paper, paper_muted, paper_shade, deep, deep_muted,
deep_shade, mark) and the tone names ``asterisk.ground``, ``asterisk.ink``,
``asterisk.ink_muted`` and ``asterisk.ground_shade``, which each slide points at
the paper or the deep entries as it opens; grays and accents re-tinted.
Config: ``asterisk.columns``, ``asterisk.gutter``, ``asterisk.caption.fontsize``,
``asterisk.index.fontsize``, ``asterisk.stats.fontsize``,
``asterisk.bars.fontsize``; ``table.*`` restyled.
Directives: ``tone: light|deep`` and ``gridlines: True|False`` hold for every
later content slide; ``section:`` is the running section, numbered in the
header, and with ``cover: True`` the cover is that section's divider.
Commands: ``> tone : "deep"`` (first line of a slide) and ``> gridlines``, for
one slide; ``> column break`` inside a ``markdown columns`` body.
Fences: ``markdown index``, ``markdown stats``, ``markdown bars``,
``markdown columns``.
Fonts: Instrument Sans.
Footer: the page number, at the right end of the running header.
Defines: ``background``, ``on_slide_start``, ``add_cover``, ``add_title``,
``add_footer``.
"""

from __future__ import annotations

import functools
import math
import re

from ..composition.layout import Region
from ..config import config
from ..core.authoring import eval_props
from ..core.directive import Directive
from ..core.element import Element, measure_all
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.shapes import Line, Polygon, Rectangle
from ..elements.text import Text
from ..parser.ir import Block, Bold, BulletList, Heading, MethodCall, OrderedList
from ..parser.serialize import inlines_to_markdown

_PT_TO_CM = 2.54 / 72.0

# Each tone name and the palette entry it points at under a tone.
_TONE_COLORS = {
    "light": {
        "asterisk.ground": "asterisk.paper",
        "asterisk.ink": "asterisk.deep",
        "asterisk.ink_muted": "asterisk.deep_muted",
        "asterisk.ground_shade": "asterisk.paper_shade",
    },
    "deep": {
        "asterisk.ground": "asterisk.deep",
        "asterisk.ink": "asterisk.paper",
        "asterisk.ink_muted": "asterisk.paper_muted",
        "asterisk.ground_shade": "asterisk.deep_shade",
    },
}

# The number a bar's figure encodes: digits with optional thousands commas and
# a decimal part.
_FIGURE_NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")

_HAIRLINE = 0.01  # stroke width of every grid line and rule, in cm


def column_lefts(left: float, width: float, columns: int, gutter: float) -> list[float]:
    """Return the left edge of each of ``columns`` columns splitting the span
    ``[left, left + width]`` with ``gutter`` between neighbours.
    """
    column_width = column_span(width, columns, gutter, 1)
    return [left + i * (column_width + gutter) for i in range(columns)]


def column_span(width: float, columns: int, gutter: float, span: int) -> float:
    """Return the width of ``span`` adjacent columns, gutters between them
    included, of a ``width`` split into ``columns`` columns.
    """
    column_width = (width - (columns - 1) * gutter) / columns
    return span * column_width + (span - 1) * gutter


def asterisk(center: tuple[float, float], size: float, color: str) -> Polygon:
    """Return a six-armed asterisk of ``size`` cm across, centred on ``center``."""
    cx, cy = center
    radius, half_arm = size / 2, 0.085 * size
    points = []
    for k in range(6):
        angle = math.radians(90 + 60 * k)
        ux, uy = math.cos(angle), math.sin(angle)
        points.append(
            (cx + radius * ux + half_arm * uy, cy + radius * uy - half_arm * ux)
        )
        points.append(
            (cx + radius * ux - half_arm * uy, cy + radius * uy + half_arm * ux)
        )
        notch = angle + math.radians(30)
        points.append(
            (cx + 2 * half_arm * math.cos(notch), cy + 2 * half_arm * math.sin(notch))
        )
    return Polygon(points, fill_color=color)


def _cross(x: float, y: float, arm: float, color: str) -> list[Line]:
    """Return the two strokes of a cross mark of half-width ``arm`` at ``(x, y)``."""
    return [
        Line((x - arm, y), (x + arm, y), stroke_color=color, stroke_width=_HAIRLINE),
        Line((x, y - arm), (x, y + arm), stroke_color=color, stroke_width=_HAIRLINE),
    ]


def _fitted_texts(
    sources: list[str], fontsize: float, max_width: float, **text_kwargs
) -> list[Text]:
    """Return one :class:`Text` per source at ``fontsize``, shrunk together so
    the widest fits ``max_width``. One measurement pass reads the widths.
    """
    texts = [Text(source, fontsize=fontsize, **text_kwargs) for source in sources]
    measure_all(texts)
    widest = max(text.get_width() for text in texts)
    if widest <= max_width:
        return texts
    fontsize *= max_width / widest
    return [Text(source, fontsize=fontsize, **text_kwargs) for source in sources]


def _fence_options(args: str, valid: tuple[str, ...], fence: str) -> dict:
    """Return the options of a ``markdown <fence>`` line, raising on a name
    outside ``valid``.
    """
    options = eval_props(args)
    unknown = sorted(set(options) - set(valid))
    if unknown:
        names = ", ".join(repr(name) for name in unknown)
        raise ValueError(
            f"unknown 'markdown {fence}' option(s) {names}; valid: {', '.join(valid)}"
        )
    return options


def _single_list(
    blocks: list[Block], fence: str, example: str
) -> BulletList | OrderedList:
    """Return the one list a ``markdown <fence>`` body holds, raising otherwise."""
    if len(blocks) != 1 or not isinstance(blocks[0], (BulletList, OrderedList)):
        raise ValueError(
            f"a 'markdown {fence}' body is one list, one item per entry: {example!r}"
        )
    return blocks[0]


def _figure_items(blocks: list[Block], fence: str) -> list[tuple[str, str]]:
    """Return the ``(figure, caption)`` of each item of a figure fence's list.

    An item opens with its figure in bold, and the caption is the rest of its
    first line.
    """
    example = "- **34%** of trips start after midnight"
    items = []
    for item in _single_list(blocks, fence, example).items:
        inlines = item.blocks[0].inlines
        if not inlines or not isinstance(inlines[0], Bold):
            raise ValueError(
                f"each 'markdown {fence}' item opens with its figure in bold "
                f"({example!r}); got {inlines_to_markdown(inlines)!r}"
            )
        items.append(
            (
                inlines_to_markdown(inlines[0].children),
                inlines_to_markdown(inlines[1:]).strip(),
            )
        )
    return items


def _items(value: str | list[str] | None) -> list[str]:
    """Return a cover property as a list of lines: none, one, or its items."""
    if value is None:
        return []
    return [value] if isinstance(value, str) else list(value)


def _hard_lines(value: str | list[str]) -> str:
    """Return a cover property as Markdown text, one line per item."""
    return " \\\n".join(_items(value))


class _ColumnBlock(Group):
    """A :class:`Group` laid out on the template's columns, in a local frame
    whose origin is its top-left corner.

    ``__init__`` resolves the shared options and calls :meth:`build`, which
    returns every element the block draws. An invisible frame of ``width`` by
    ``height`` holds the block's box.
    """

    def __init__(
        self,
        *,
        width: float,
        height: float,
        columns: int | None = None,
        gutter: float | None = None,
        **group_kwargs,
    ) -> None:
        super().__init__(anchor="top-left", **group_kwargs)
        self.width = width
        self.height = height
        self.columns = config.get("asterisk.columns") if columns is None else columns
        self.gutter = config.get("asterisk.gutter") if gutter is None else gutter
        self.column_lefts = column_lefts(0.0, width, self.columns, self.gutter)
        self.column_width = column_span(width, self.columns, self.gutter, 1)
        self.add(
            Rectangle(width, height, pos=(0.0, 0.0), anchor="top-left", fill_opacity=0)
        )
        for element in self.build():
            self.add(element)

    def build(self) -> list[Element]:
        raise NotImplementedError


class IndexList(_ColumnBlock):
    """A ruled list of entries, each numbered flush right.

    Parameters
    ----------
    entries : list[str]
        The entries as Markdown text, top to bottom.
    numbers : list[str]
        The number printed at the right end of each entry's row.
    width, height : float
        Extent of the list in cm. The rows keep their pitch from ``fontsize``;
        rows taller than ``height`` together shrink the type to fit it.
    fontsize : float or None, optional
        Entry size in points. ``None`` reads ``asterisk.index.fontsize``.
    columns, gutter
        See :class:`StatRow`.
    """

    def __init__(
        self,
        entries: list[str],
        numbers: list[str],
        *,
        fontsize: float | None = None,
        **block_kwargs,
    ) -> None:
        self.entries = entries
        self.numbers = numbers
        self.fontsize = (
            config.get("asterisk.index.fontsize") if fontsize is None else fontsize
        )
        super().__init__(**block_kwargs)

    def build(self) -> list[Element]:
        pitch_per_point = 1.55 * _PT_TO_CM
        fontsize = min(
            self.fontsize, self.height / (len(self.entries) * pitch_per_point)
        )
        pitch = fontsize * pitch_per_point
        descent = 0.32 * fontsize * _PT_TO_CM
        number_room = 2 * fontsize * _PT_TO_CM
        members: list[Element] = []
        for index, (entry, number) in enumerate(zip(self.entries, self.numbers)):
            row_bottom = -(index + 1) * pitch
            members.append(
                Text(
                    entry,
                    fontsize=fontsize,
                    letter_spacing=-0.015,
                    fill_color="asterisk.ink",
                    max_width=self.width - number_room,
                    pos=(0.0, row_bottom + descent),
                    anchor="bottom-left",
                )
            )
            members.append(
                Text(
                    number,
                    fontsize=fontsize,
                    fill_color="asterisk.ink",
                    pos=(self.width, row_bottom + descent),
                    anchor="bottom-right",
                )
            )
            members.append(
                Line(
                    (0.0, row_bottom),
                    (self.width, row_bottom),
                    stroke_color="asterisk.ink",
                    stroke_opacity=0.55,
                    stroke_width=_HAIRLINE,
                )
            )
        return members


class StatRow(_ColumnBlock):
    """A row of figures, one per column: the caption hangs from the top, the
    figure sits on the bottom edge, and a hairline runs down the column's
    left edge between them.

    Parameters
    ----------
    items : list[tuple[str, str]]
        ``(figure, caption)`` pairs, one per column from the left; at most
        ``columns`` of them.
    width, height : float
        Extent of the row in cm.
    fontsize : float or None, optional
        Figure size in points, shrunk together when the widest figure is
        wider than its column. ``None`` reads ``asterisk.stats.fontsize``.
    caption_fontsize : float or None, optional
        Caption size in points. ``None`` reads ``asterisk.caption.fontsize``.
    columns : int or None, optional
        Number of grid columns across ``width``. ``None`` reads
        ``asterisk.columns``.
    gutter : float or None, optional
        Space between columns in cm. ``None`` reads ``asterisk.gutter``.
    """

    inset = 0.22  # distance from a column's hairline to its text, in cm

    def __init__(
        self,
        items: list[tuple[str, str]],
        *,
        fontsize: float | None = None,
        caption_fontsize: float | None = None,
        **block_kwargs,
    ) -> None:
        self.items = items
        self.fontsize = (
            config.get("asterisk.stats.fontsize") if fontsize is None else fontsize
        )
        self.caption_fontsize = (
            config.get("asterisk.caption.fontsize")
            if caption_fontsize is None
            else caption_fontsize
        )
        super().__init__(**block_kwargs)
        if len(items) > self.columns:
            raise ValueError(
                f"a row of figures holds at most {self.columns} items "
                f"(asterisk.columns), got {len(items)}"
            )

    def build(self) -> list[Element]:
        text_width = self.column_width - self.inset
        figures = _fitted_texts(
            [figure for figure, _ in self.items],
            self.fontsize,
            text_width - 0.15,
            letter_spacing=-0.03,
            fill_color="asterisk.ink",
            anchor="bottom-left",
        )
        members: list[Element] = []
        for left, figure, (_, caption) in zip(self.column_lefts, figures, self.items):
            members.append(
                Line(
                    (left, 0.0),
                    (left, -self.height),
                    stroke_color="asterisk.ink",
                    stroke_opacity=0.45,
                    stroke_width=_HAIRLINE,
                )
            )
            members.append(
                Text(
                    caption,
                    fontsize=self.caption_fontsize,
                    fill_color="asterisk.ink",
                    max_width=text_width,
                    line_gap=0.08,
                    pos=(left + self.inset, 0.0),
                    anchor="top-left",
                )
            )
            figure.move_to((left + self.inset, -self.height))
            members.append(figure)
        return members


class ValueBars(_ColumnBlock):
    """A row of solid blocks, one per column, whose heights encode the values
    of their figures; the figure sits inside the block's foot and the caption
    stands on its top.

    The value of a figure is the first number in it. Every figure carrying a
    ``%`` reads against 100; any other set reads against its largest value.

    Parameters
    ----------
    items : list[tuple[str, str]]
        ``(figure, caption)`` pairs, one per column from the left.
    width, height : float
        Extent of the row in cm; the tallest block leaves room above it for
        three caption lines.
    fontsize : float or None, optional
        Figure size in points. ``None`` reads ``asterisk.bars.fontsize``.
    caption_fontsize, columns, gutter
        See :class:`StatRow`.
    """

    padding = 0.18  # space between a block's edges and its figure, in cm

    def __init__(
        self,
        items: list[tuple[str, str]],
        *,
        fontsize: float | None = None,
        caption_fontsize: float | None = None,
        **block_kwargs,
    ) -> None:
        self.items = items
        self.values = []
        for figure, _ in items:
            match = _FIGURE_NUMBER_RE.search(figure)
            if match is None:
                raise ValueError(
                    f"the bar figure {figure!r} carries no number for its height"
                )
            self.values.append(float(match.group().replace(",", "")))
        self.fontsize = (
            config.get("asterisk.bars.fontsize") if fontsize is None else fontsize
        )
        self.caption_fontsize = (
            config.get("asterisk.caption.fontsize")
            if caption_fontsize is None
            else caption_fontsize
        )
        super().__init__(**block_kwargs)
        if len(items) > self.columns:
            raise ValueError(
                f"a row of bars holds at most {self.columns} items "
                f"(asterisk.columns), got {len(items)}"
            )

    def build(self) -> list[Element]:
        figures = _fitted_texts(
            [figure for figure, _ in self.items],
            self.fontsize,
            self.column_width - 2 * self.padding,
            letter_spacing=-0.03,
            fill_color="asterisk.ground",
            anchor="bottom-left",
        )
        figure_height = max(figure.get_height() for figure in figures)
        caption_room = 3 * 1.3 * self.caption_fontsize * _PT_TO_CM + 0.2
        tallest = self.height - caption_room
        shortest = figure_height + 2 * self.padding
        scale = (
            100.0
            if all("%" in figure for figure, _ in self.items)
            else max(self.values)
        )

        members: list[Element] = []
        for left, figure, value, (_, caption) in zip(
            self.column_lefts, figures, self.values, self.items
        ):
            block_height = max(shortest, tallest * min(value / scale, 1.0))
            members.append(
                Rectangle(
                    self.column_width,
                    block_height,
                    fill_color="asterisk.ink",
                    pos=(left, -self.height),
                    anchor="bottom-left",
                )
            )
            figure.move_to((left + self.padding, -self.height + self.padding))
            members.append(figure)
            members.append(
                Text(
                    caption,
                    fontsize=self.caption_fontsize,
                    fill_color="asterisk.ink",
                    max_width=self.column_width,
                    line_gap=0.08,
                    pos=(left, -self.height + block_height + 0.2),
                    anchor="bottom-left",
                )
            )
        return members


class PresentationTemplate(PresentationTemplateBase):
    fonts = ["Instrument Sans"]
    directive_properties = {
        "tone": "'light' or 'deep': the ground of every later content slide",
        "gridlines": "True draws the column hairlines on every later content slide",
        "section": (
            "the running section, numbered in the header; with 'cover: True' "
            "the cover is that section's divider"
        ),
    }

    commands = {
        "tone": "the ground of this slide: light or deep",
        "gridlines": "the column hairlines on this slide, drawn or left out",
        "column_break": "the next column of a 'markdown columns' body",
    }

    def setup(self) -> None:
        palette = {
            "asterisk.paper": "#E9E5DA",
            "asterisk.paper_muted": "#9AA3C4",
            "asterisk.paper_shade": "#DCD7C9",
            "asterisk.deep": "#16285C",
            "asterisk.deep_muted": "#5F6788",
            "asterisk.deep_shade": "#21356F",
            "asterisk.mark": "#FF5A1F",
        }
        config.colors.set_multiple(
            {
                **palette,
                "black": "#121E44",
                "darkest_gray": "#1E2A50",
                "darker_gray": "#323D60",
                "dark_gray": "#5F6788",
                "gray": "#A7ABB9",
                "lighter_gray": "#D3D1C8",
                "lightest_gray": "#DFDBD0",
                "white": "#F4F1EA",
                "red": "#D8432E",
                "orange": "#FF5A1F",
                "yellow": "#E3A928",
                "green": "#3E8A5E",
                "aqua": "#3A8C9A",
                "blue": "#2F55C4",
                "purple": "#6A4C9C",
                **{
                    name: palette[source]
                    for name, source in _TONE_COLORS["light"].items()
                },
            }
        )

        font = "Instrument Sans"
        config.set_multiple(
            {
                "asterisk.columns": 4,
                "asterisk.gutter": 0.4,
                "asterisk.caption.fontsize": 7.5,
                "asterisk.index.fontsize": 17.0,
                "asterisk.stats.fontsize": 46.0,
                "asterisk.bars.fontsize": 34.0,
                "text.font": font,
                "text.fontsize": 10.0,
                "text.color": "asterisk.ink",
                "text.line_gap": 0.17,
                "region.content.arrange_gap": 0.32,
                "title.font": font,
                "title.fontweight": 500,
                "title.fontsize": 22.0,
                "title.color": "asterisk.ink",
                "subtitle.font": font,
                "subtitle.fontsize": 8.5,
                "subtitle.color": "asterisk.ink_muted",
                "h3.font": font,
                "h3.fontweight": 600,
                "h3.fontsize": 11.0,
                "h3.color": "asterisk.ink",
                "h4.font": font,
                "h4.fontweight": 600,
                "h4.fontsize": 10.0,
                "h4.color": "asterisk.ink",
                "h5.font": font,
                "h5.fontweight": 600,
                "h5.fontsize": 9.0,
                "h5.color": "asterisk.ink_muted",
                "h6.font": font,
                "h6.fontweight": 600,
                "h6.fontsize": 8.0,
                "h6.color": "asterisk.ink_muted",
                "cover.title.font": font,
                "cover.title.fontweight": 500,
                "cover.title.fontsize": 40.0,
                "cover.title.color": "asterisk.ink",
                "cover.subtitle.font": font,
                "cover.subtitle.fontsize": 11.0,
                "cover.subtitle.color": "asterisk.ink",
                "cover.author.font": font,
                "cover.author.fontsize": 7.5,
                "cover.author.color": "asterisk.ink_muted",
                "math.fontsize": 11.0,
                "math.color": "asterisk.ink",
                "footer.font": font,
                "footer.fontsize": 6.5,
                "footer.color": "asterisk.ink",
                "table.fontsize": 9.0,
                "table.header_fontweight": 600,
                "table.header_color": "asterisk.ink_muted",
                "table.rules": "rows",
                "table.rule_color": "asterisk.ink_muted",
                "table.outer_rule_width": 0.025,
                "table.inner_rule_width": 0.01,
                "table.padding_x": 0.22,
                "table.padding_y": 0.16,
                "list.bullet.symbols": ["dash", "square", "dash"],
            }
        )

        self._tone = "light"
        self._gridlines = False
        self._slide_tone = "light"
        self._slide_gridlines = False
        self._label: str | None = None
        self._section: str | None = None
        self._section_number = 0

    def setup_layout(self) -> None:
        # The running header takes the top 1 cm, the title band the next 1.8 cm.
        self.layout.get("title").adjust_borders(
            top=-1.0, bottom=0.8
        ).set_anchor_default("top-left")
        self.layout.get("content").adjust_borders(top=-1.05, bottom=-0.2)

    # --- Grid geometry ------------------------------------------------------
    def _grid_lefts(self) -> list[float]:
        """Return the left edge of every grid column."""
        content = self.layout.get("content")
        return column_lefts(
            content.left.x,
            content.width,
            config.get("asterisk.columns"),
            config.get("asterisk.gutter"),
        )

    def _grid_span(self, span: int) -> float:
        """Return the width of ``span`` adjacent grid columns."""
        return column_span(
            self.layout.get("content").width,
            config.get("asterisk.columns"),
            config.get("asterisk.gutter"),
            span,
        )

    # --- Directives ---------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Record the tone, the gridlines switch and the running section, then
        run the base directive handling.
        """
        tone = directive.get("tone")
        if tone is not None:
            if tone not in _TONE_COLORS:
                raise ValueError(
                    f"'tone: {tone}' is not an asterisk tone; use one of "
                    f"{', '.join(_TONE_COLORS)}"
                )
            self._tone = tone
        gridlines = directive.get("gridlines")
        if gridlines is not None:
            if not isinstance(gridlines, bool):
                raise ValueError(f"'gridlines: {gridlines}' takes True or False")
            self._gridlines = gridlines
        section = directive.get("section")
        if section is not None:
            self._section = str(section)
            self._section_number += 1
        super().on_directive(directive)

    # --- Slide kind -------------------------------------------------------
    def on_slide_start(self) -> None:
        """Take the tone and the gridlines switch the directives hold (a cover
        is deep) and point the tone colours at the slide's tone.
        """
        self._slide_tone = "deep" if self.current_slide.is_cover else self._tone
        self._slide_gridlines = self._gridlines
        self._point_tone_colors()

    def _point_tone_colors(self) -> None:
        """Point every tone colour at its palette entry under the slide's tone."""
        config.colors.set_multiple(
            {
                name: config.colors.get(source)
                for name, source in _TONE_COLORS[self._slide_tone].items()
            }
        )

    def tone(self, name: str) -> None:
        """Give this slide the ``"light"`` or ``"deep"`` ground.

        The first line of the slide: the title is built again in the new
        colours, and content already added raises.
        """
        if name not in _TONE_COLORS:
            raise ValueError(
                f"\"> tone : {name!r}\" is not an asterisk tone; use one of "
                f"{', '.join(map(repr, _TONE_COLORS))}"
            )
        self.check_first_line("tone")
        self._slide_tone = name
        self._point_tone_colors()
        self.rebuild_title()

    def gridlines(self, show: bool = True) -> None:
        """Draw the column hairlines on this slide, or leave them out with
        ``show=False``.
        """
        self._slide_gridlines = show

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return the slide's backdrop: the grid in its tone, plus the running
        header on a content slide.
        """
        if self.current_slide.is_cover:
            return self._backdrop(self._slide_tone, "cover").copy()
        kind = "gridlines" if self._slide_gridlines else "marks"
        backdrop = self._backdrop(self._slide_tone, kind).copy()
        for element in self._running_header():
            backdrop.add(element)
        return backdrop

    def _foot_rule_y(self) -> float:
        """Return the height of a cover's foot rule."""
        return -config.slide_height / 2 + 1.25

    @functools.cache
    def _backdrop(self, tone: str, kind: str) -> Group:
        """Return the ground of ``tone`` with the grid.

        Every kind carries the header rule, ticked at each column, and cross
        marks in the margins and the gutters. ``"gridlines"`` adds the column
        hairlines down the content region; ``"cover"`` adds a foot rule with a
        hairline at every column edge below it.
        """
        W, H = config.slide_width, config.slide_height
        ink = _TONE_COLORS[tone]["asterisk.ink"]
        ground = _TONE_COLORS[tone]["asterisk.ground"]
        content = self.layout.get("content")
        column_width = self._grid_span(1)
        lefts = self._grid_lefts()
        edges = [x for left in lefts for x in (left, left + column_width)]
        rule_y = H / 2 - 0.72
        rule = {"stroke_color": ink, "stroke_opacity": 0.6, "stroke_width": _HAIRLINE}
        hairline = {
            "stroke_color": ink,
            "stroke_opacity": 0.14,
            "stroke_width": _HAIRLINE,
        }

        group = Group(anchor="top-left")
        group.add(Rectangle(W, H, fill_color=ground))
        group.add(Line((content.left.x, rule_y), (content.right.x, rule_y), **rule))
        for x in [*lefts, content.right.x]:
            group.add(Line((x, rule_y), (x, rule_y - 0.14), **rule))
        if kind == "gridlines":
            for x in edges:
                group.add(Line((x, content.top.y), (x, content.bottom.y), **hairline))
            for y in (content.top.y, content.bottom.y):
                group.add(Line((content.left.x, y), (content.right.x, y), **hairline))
        if kind == "cover":
            foot_y = self._foot_rule_y()
            group.add(Line((content.left.x, foot_y), (content.right.x, foot_y), **rule))
            for x in edges:
                group.add(Line((x, foot_y), (x, -H / 2), **hairline))

        gutter = config.get("asterisk.gutter")
        margin_left = (content.left.x - W / 2) / 2
        marks = [(x, content.top.y) for x in (margin_left, -margin_left)]
        if kind != "cover":
            gutter_centers = [left - gutter / 2 for left in lefts[1:]]
            marks += [
                (x, content.bottom.y)
                for x in (margin_left, *gutter_centers, -margin_left)
            ]
        for x, y in marks:
            for stroke in _cross(x, y, 0.09, ink):
                stroke.set_stroke_opacity(0.7)
                group.add(stroke)
        return group

    def _running_header(self) -> list[Element]:
        """Return the header row above the rule: the asterisk and the deck's
        label across the first two columns, the numbered section in the third.
        """
        H = config.slide_height
        lefts = self._grid_lefts()
        baseline = H / 2 - 0.5
        style = {
            "font": config.get("footer.font"),
            "fontsize": config.get("footer.fontsize"),
            "weight": config.get("footer.fontweight"),
            "fill_color": config.get("footer.color"),
            "anchor": "bottom-left",
        }
        mark_size = 0.2
        elements: list[Element] = [
            asterisk(
                (lefts[0] + mark_size / 2, baseline + 0.07), mark_size, "asterisk.mark"
            )
        ]
        if self._label is not None:
            elements.append(
                Text(
                    self._label,
                    max_width=self._grid_span(2) - 0.4,
                    pos=(lefts[0] + 0.4, baseline),
                    **style,
                )
            )
        if self._section is not None and len(lefts) > 2:
            elements.append(
                Text(
                    f"{self._section_number:02d}  {self._section}",
                    max_width=self._grid_span(1),
                    pos=(lefts[2], baseline),
                    **style,
                )
            )
        return elements

    def add_footer(self, show_total: bool = False) -> Group:
        """Build the page number at the right end of the running header, two
        digits wide, with ``/<total>`` when ``show_total``.
        """
        if show_total and self.total_slides is None:
            raise ValueError(
                "add_footer(show_total=True) needs a declared total in the presentation"
            )
        number = f"{self.current_slide.number:02d}"
        label = f"{number} / {self.total_slides:02d}" if show_total else number
        content = self.layout.get("content")
        return Group(
            [
                Text(
                    label,
                    font=config.get("footer.font"),
                    fontsize=config.get("footer.fontsize"),
                    weight=config.get("footer.fontweight"),
                    fill_color=config.get("footer.color"),
                    pos=(content.right.x, config.slide_height / 2 - 0.5),
                    anchor="bottom-right",
                )
            ]
        )

    # --- Cover --------------------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build a cover: the section divider when the directive carries a
        ``section``, the title cover otherwise.
        """
        if props.get("section") is not None:
            return self._section_cover(title, props)
        if self._label is None:
            self._label = title
        return self._title_cover(title, props)

    def _title_cover(self, title: str, props: dict) -> Group:
        """Build the title cover: the asterisk and the subtitle hung from the
        top, the title standing on the foot rule, and one cell under the rule
        per author and per date, column by column.
        """
        H = config.slide_height
        content = self.layout.get("content")
        lefts = self._grid_lefts()
        top = H / 2 - 1.0
        foot_rule = self._foot_rule_y()
        meta_baseline = foot_rule - 0.4
        mark_size = 1.1

        elements: list[Element] = [
            asterisk(
                (lefts[0] + mark_size / 2, top - mark_size / 2),
                mark_size,
                "asterisk.mark",
            )
        ]
        subtitle = props.get("subtitle")
        if subtitle:
            elements.append(
                Text(
                    _hard_lines(subtitle),
                    font=config.get("cover.subtitle.font"),
                    fontsize=config.get("cover.subtitle.fontsize"),
                    weight=config.get("cover.subtitle.fontweight"),
                    fill_color=config.get("cover.subtitle.color"),
                    max_width=self._grid_span(2),
                    line_gap=0.12,
                    pos=(lefts[-2], top),
                    anchor="top-left",
                )
            )
        title_text = Text(
            title,
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            letter_spacing=-0.035,
            line_gap=0.2,
            max_width=self._grid_span(max(len(lefts) - 1, 1)),
            pos=(lefts[0], foot_rule + 0.65),
            anchor="bottom-left",
        )
        self.fit_text_height([title_text], top - mark_size - 0.4 - (foot_rule + 0.65))
        elements.append(title_text)

        cells = _items(props.get("author")) + _items(props.get("date"))
        if len(cells) > len(lefts):
            cells[len(lefts) - 1 :] = [", ".join(cells[len(lefts) - 1 :])]
        for left, cell in zip(lefts, cells):
            elements.append(
                Text(
                    cell,
                    font=config.get("cover.author.font"),
                    fontsize=config.get("cover.author.fontsize"),
                    weight=config.get("cover.author.fontweight"),
                    fill_color=config.get("cover.author.color"),
                    max_width=self._grid_span(1) - 0.3,
                    pos=(left + 0.15, meta_baseline),
                    anchor="bottom-left",
                )
            )
        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices(
                (content.left.x, H / 2 - 0.7), (content.right.x, meta_baseline)
            )
            elements += self.cover_logos(logos, frame)

        members = Group(elements)
        self.current_slide.add(members)
        return members

    def _section_cover(self, title: str, props: dict) -> Group:
        """Build a section divider: the section number standing huge on the
        foot rule, the title on the same baseline two columns from the right,
        and the subtitle hung from the top above it.
        """
        H = config.slide_height
        lefts = self._grid_lefts()
        top = H / 2 - 1.0
        baseline = self._foot_rule_y() + 0.25
        title_left = lefts[-2] if len(lefts) > 1 else lefts[0]
        text_width = self._grid_span(min(2, len(lefts)))

        title_text = Text(
            title,
            font=config.get("cover.title.font"),
            fontsize=24,
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            letter_spacing=-0.025,
            line_gap=0.15,
            max_width=text_width,
            pos=(title_left, baseline),
            anchor="bottom-left",
        )
        elements: list[Element] = [
            asterisk((lefts[0] + 0.25, top - 0.25), 0.5, "asterisk.mark"),
            Text(
                f"{self._section_number:02d}",
                font=config.get("cover.title.font"),
                fontsize=170,
                weight=config.get("cover.title.fontweight"),
                fill_color="asterisk.ink",
                letter_spacing=-0.05,
                pos=(lefts[0] - 0.12, baseline),
                anchor="bottom-left",
            ),
            title_text,
        ]
        room = top - baseline - 0.5
        subtitle = props.get("subtitle")
        if subtitle:
            subtitle_text = Text(
                _hard_lines(subtitle),
                font=config.get("cover.subtitle.font"),
                fontsize=config.get("cover.subtitle.fontsize"),
                weight=config.get("cover.subtitle.fontweight"),
                fill_color="asterisk.ink_muted",
                max_width=text_width,
                line_gap=0.12,
                pos=(title_left, top),
                anchor="top-left",
            )
            elements.append(subtitle_text)
            room -= subtitle_text.get_height() + 0.5
        self.fit_text_height([title_text], room)

        members = Group(elements)
        self.current_slide.add(members)
        return members

    # --- Content title ------------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title, stacked in the title band across
        every column but the last, and the subtitle hung in the last column.
        """
        slide = self.current_slide
        title_region = self.layout.get("title")
        lefts = self._grid_lefts()

        members = Group()

        if slide.title is not None:
            title_width = config.get("title.max_width")
            if title_width is None:
                title_width = self._grid_span(max(len(lefts) - 1, 1))
            title = Text(
                slide.title,
                font=config.get("title.font"),
                fontsize=config.get("title.fontsize"),
                weight=config.get("title.fontweight"),
                fill_color=config.get("title.color"),
                letter_spacing=-0.02,
                line_gap=0.12,
                max_width=title_width,
            )
            title_region.add(title)
            members.add(title)

        if slide.subtitle is not None:
            subtitle_width = config.get("subtitle.max_width")
            if subtitle_width is None:
                subtitle_width = self._grid_span(1)
            subtitle = Text(
                slide.subtitle,
                font=config.get("subtitle.font"),
                fontsize=config.get("subtitle.fontsize"),
                weight=config.get("subtitle.fontweight"),
                fill_color=config.get("subtitle.color"),
                max_width=subtitle_width,
                line_gap=0.08,
                pos=(lefts[-1], title_region.top.y),
                anchor="top-left",
            )
            members.add(subtitle)

        slide.add(members)
        return members

    # --- Fences -------------------------------------------------------------
    def _add_column_block(self, block: _ColumnBlock, region: Region) -> _ColumnBlock:
        block.indent = self.content_indent
        self.current_slide.add(block)
        region.add(block)
        return block

    def add_index(self, blocks: list[Block], args: str) -> IndexList:
        """Render a ``markdown index`` body, one list, as a ruled list of its
        items numbered flush right; an ordered list keeps its numbering.

        Options: ``fontsize``, the entry size in points.
        """
        options = _fence_options(args, ("fontsize",), "index")
        entries_list = _single_list(blocks, "index", "- Introduction")
        start = entries_list.start if isinstance(entries_list, OrderedList) else 1
        entries = [
            inlines_to_markdown(item.blocks[0].inlines) for item in entries_list.items
        ]
        region = self.resolve_region("active")
        return self._add_column_block(
            IndexList(
                entries,
                [str(start + i) for i in range(len(entries))],
                width=region.width - self.content_indent,
                height=region.height,
                **options,
            ),
            region,
        )

    def add_stats(self, blocks: list[Block], args: str) -> StatRow:
        """Render a ``markdown stats`` body, one list of ``- **figure** caption``
        items, as a :class:`StatRow` spanning the active region.

        Options: ``height`` in cm (the region's height by default),
        ``fontsize`` and ``caption_fontsize`` in points.
        """
        options = _fence_options(
            args, ("height", "fontsize", "caption_fontsize"), "stats"
        )
        items = _figure_items(blocks, "stats")
        region = self.resolve_region("active")
        options.setdefault("height", region.height)
        return self._add_column_block(
            StatRow(items, width=region.width - self.content_indent, **options), region
        )

    def add_bars(self, blocks: list[Block], args: str) -> ValueBars:
        """Render a ``markdown bars`` body, one list of ``- **figure** caption``
        items, as :class:`ValueBars` spanning the active region.

        Options: ``height`` in cm (the region's height by default),
        ``fontsize`` and ``caption_fontsize`` in points.
        """
        options = _fence_options(
            args, ("height", "fontsize", "caption_fontsize"), "bars"
        )
        items = _figure_items(blocks, "bars")
        region = self.resolve_region("active")
        options.setdefault("height", region.height)
        return self._add_column_block(
            ValueBars(items, width=region.width - self.content_indent, **options),
            region,
        )

    def add_columns(self, blocks: list[Block], args: str) -> None:
        """Render a ``markdown columns`` body as text in narrow grid columns.

        ``count`` (one less than ``asterisk.columns`` by default) text columns
        fill the right of the active region; a ``###`` heading opening the
        body goes into the grid columns left of them, or atop the first text
        column when the text takes them all. A ``> column break`` line moves
        the blocks after it to the next column; with none, the blocks are
        dealt out in order, each column taking an even share of the
        characters. The columns split the whole region, as a ``> grid`` does.
        """
        columns = config.get("asterisk.columns")
        options = _fence_options(args, ("count",), "columns")
        count = options.get("count", max(columns - 1, 1))
        if not 1 <= count <= columns:
            raise ValueError(
                f"'markdown columns : count={count}' takes 1 to {columns} "
                "(asterisk.columns)"
            )

        heading = None
        if blocks and isinstance(blocks[0], Heading):
            heading, *blocks = blocks
        if any(isinstance(b, MethodCall) and b.name == "column_break" for b in blocks):
            groups: list[list[Block]] = [[]]
            for block in blocks:
                if isinstance(block, MethodCall) and block.name == "column_break":
                    groups.append([])
                else:
                    groups[-1].append(block)
            if len(groups) > count:
                raise ValueError(
                    f"'markdown columns' holds {len(groups) - 1} '> column break' "
                    f"lines for {count} columns"
                )
        else:
            groups = _deal_blocks(blocks, count)

        target = self.resolve_region("active")
        previous = next(
            name
            for name, region in self.layout.regions.items()
            if region is self.layout.active
        )
        lead = columns - count
        labels = [f"columns_{i + 1}" for i in range(count)]
        cells = target.grid(
            [["columns_lead"] * lead + labels], hgap=config.get("asterisk.gutter")
        )
        for label, cell in cells.items():
            self.layout.add(label, cell)

        if heading is not None:
            self.set_active_region("columns_lead" if lead else labels[0])
            self.dispatch_block(heading)
        for label, group in zip(labels, groups):
            self.set_active_region(label)
            for block in group:
                self.dispatch_block(block)
        self.set_active_region(previous)

    def column_break(self) -> None:
        """Move to the next column of a ``markdown columns`` body."""
        raise ValueError(
            "'> column break' only works inside a 'markdown columns' block"
        )


def _deal_blocks(blocks: list[Block], count: int) -> list[list[Block]]:
    """Deal ``blocks`` in order into ``count`` columns, closing a column once
    it holds its even share of the characters.
    """
    weights = [len(repr(block)) for block in blocks]
    share = sum(weights) / count
    groups: list[list[Block]] = [[] for _ in range(count)]
    column, filled = 0, 0.0
    for block, weight in zip(blocks, weights):
        if (
            column < count - 1
            and filled > 0
            and filled + weight / 2 > share * (column + 1)
        ):
            column += 1
        groups[column].append(block)
        filled += weight
    return groups
