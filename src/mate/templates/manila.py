"""Manila template: A typed form on yellowish paper, with red stamps.

Every slide is a typed, printed form on manila paper: a frame open on the left
and closed by a rule on the right, a strip of metadata fields along the top,
the title in a band under it with the deck's file code in a cell of its own,
double rules, and a footer line of form fields with the sheet number. Tables
are ruled grids whose header cells are label tabs.
Colours: ``manila.*`` (paper, paper_fleck, ink, faded_ink, stamp, tab_text),
with the grays, black, white and red re-tinted toward the paper and
the ink.
Config: ``manila.figure.fontsize`` and ``manila.figure.value_width``
size a key figure, ``manila.bar_chart.height`` the bar chart.
Fonts: Martian Mono (condensed) for titles, labels and figures, Courier Prime
for the running text and the tables.
Directives: ``header_fields`` (a mapping of label to value for the top strip),
``footer_fields`` (one text or a list for the footer line), ``stamp`` (the file
code), each holding until the next directive sets it; ``section`` opens an
uncounted section sheet and sets the running section of the top strip.
Commands: ``> cell grid``, ``> add key figure``, ``> add bar chart``,
``> add stamp``.
Bullets: ``checkbox`` and ``checkbox_checked``; a list item opening with
``[ ]`` or ``[x]`` takes the matching box.
Defines: ``background``, ``add_cover``, ``add_title``, ``add_footer``,
``add_table``, ``add_bullet_list``.
"""

from __future__ import annotations

import dataclasses
import functools
import re
from dataclasses import dataclass

import numpy as np

from ..composition.layout import Region
from ..config import config
from ..core.directive import Directive
from ..core.drawable import Drawable
from ..core.element import Element
from ..core.template import PresentationTemplateBase
from ..core.vec import VecLike
from ..elements.code import mono_metrics
from ..elements.group import Group
from ..elements.shapes import Circle, Line, Rectangle
from ..elements.table import Table
from ..elements.text import Text
from ..parser.ir import BulletList, ListItem, Paragraph, TextRun

_PT_TO_CM = 2.54 / 72.0

_LABEL_FONT = "Martian Mono"
_TAB_FONTSIZE = 5.5
_TAB_TRACKING = 0.12
_TAB_PADDING = (0.11, 0.08)  # horizontal, vertical

_THIN_RULE = 0.022
_FRAME_RULE = 0.04
_THICK_RULE = 0.08
_DOUBLE_RULE_GAP = 0.045
_DOUBLE_RULE_DEPTH = _THICK_RULE + _DOUBLE_RULE_GAP + _THIN_RULE

_CHECKBOX_PREFIX = re.compile(r"\[( |x|X)\]\s+")
_MARKUP_SPAN = re.compile(r"\[([^\]]*)\]\[[^\]]*\]")
_MARKUP_CHARS = re.compile(r"[*_`$\\]")


# --- Drawing helpers --------------------------------------------------------
def _hrule(left: float, right: float, top: float, thickness: float) -> Rectangle:
    """Return a horizontal rule from ``left`` to ``right`` hanging from ``top``."""
    return Rectangle(
        right - left,
        thickness,
        pos=(left, top),
        anchor="top-left",
        fill_color="manila.ink",
    )


def _vrule(x: float, bottom: float, top: float, thickness: float) -> Rectangle:
    """Return a vertical rule centred on ``x`` from ``bottom`` to ``top``."""
    return Rectangle(
        thickness,
        top - bottom,
        pos=(x, (top + bottom) / 2),
        fill_color="manila.ink",
    )


def _double_rule(
    left: float, right: float, y: float, downward: bool
) -> list[Rectangle]:
    """Return a thick rule and a thin one running from ``y`` into the body.

    ``downward`` hangs the pair below ``y``, thick rule first; otherwise the
    pair stands above it, thick rule at the bottom.
    """
    sign = -1 if downward else 1
    thick_top = y if downward else y + _THICK_RULE
    thin_top = (
        y + sign * (_THICK_RULE + _DOUBLE_RULE_GAP) + (0 if downward else _THIN_RULE)
    )
    return [
        _hrule(left, right, thick_top, _THICK_RULE),
        _hrule(left, right, thin_top, _THIN_RULE),
    ]


def _advance(font: str, fontsize: float, letter_spacing: float = 0.0) -> float:
    """Return the advance width in cm of one character of a monospace ``font``,
    widened by ``letter_spacing`` em.
    """
    return (
        mono_metrics(font, fontsize, "regular")[0]
        + letter_spacing * fontsize * _PT_TO_CM
    )


def _tab_size(label: str) -> tuple[float, float]:
    """Return the ``(width, height)`` of the label tab carrying ``label``."""
    advance = _advance(_LABEL_FONT, _TAB_FONTSIZE, _TAB_TRACKING)
    cap = mono_metrics(_LABEL_FONT, _TAB_FONTSIZE, "regular")[1]
    pad_x, pad_y = _TAB_PADDING
    return len(label) * advance + 2 * pad_x, cap + 2 * pad_y


def _label_tab(
    label: str,
    top_left: VecLike,
    fill_color: str = "manila.ink",
    text_color: str = "manila.tab_text",
) -> list[Element]:
    """Return a filled tab carrying ``label`` in small tracked capitals, its
    top-left corner at ``top_left``.
    """
    x, y = top_left
    width, height = _tab_size(label)
    return [
        Rectangle(width, height, pos=(x, y), anchor="top-left", fill_color=fill_color),
        Text(
            label,
            case="upper",
            font=_LABEL_FONT,
            fontsize=_TAB_FONTSIZE,
            weight=700,
            letter_spacing=_TAB_TRACKING,
            fill_color=text_color,
            pos=(x + _TAB_PADDING[0], y - height / 2),
            anchor="center-left",
        ),
    ]


def _plain(text: str) -> str:
    """Return ``text`` with its span and emphasis markup removed."""
    return _MARKUP_CHARS.sub("", _MARKUP_SPAN.sub(r"\1", text))


# --- Bullets ----------------------------------------------------------------
def _bullet_checkbox(size: float, color: str) -> Drawable:
    side = 1.6 * size
    return Rectangle(side, side, fill_opacity=0, stroke_color=color, stroke_width=0.025)


def _bullet_checkbox_checked(size: float, color: str) -> Drawable:
    side = 1.6 * size
    reach = 0.36 * side
    return Group(
        [
            Rectangle(
                side, side, fill_opacity=0, stroke_color=color, stroke_width=0.025
            ),
            Line(
                (-reach, -reach),
                (reach, reach),
                stroke_color="manila.stamp",
                stroke_width=0.04,
            ),
            Line(
                (-reach, reach),
                (reach, -reach),
                stroke_color="manila.stamp",
                stroke_width=0.04,
            ),
        ]
    )


def _checkbox_state(item: ListItem) -> tuple[bool | None, ListItem]:
    """Split a ``[ ]`` / ``[x]`` opening off a list item.

    Returns whether the box is checked (``None`` for an item with no box) and
    the item with the opening removed.
    """
    first = item.blocks[0]
    if not (
        isinstance(first, Paragraph)
        and first.inlines
        and isinstance(first.inlines[0], TextRun)
    ):
        return None, item
    match = _CHECKBOX_PREFIX.match(first.inlines[0].text)
    if match is None:
        return None, item
    rest = TextRun(first.inlines[0].text[match.end() :])
    paragraph = dataclasses.replace(first, inlines=[rest, *first.inlines[1:]])
    return match.group(1) != " ", dataclasses.replace(
        item, blocks=[paragraph, *item.blocks[1:]]
    )


# --- Elements ---------------------------------------------------------------
class Stamp(Group):
    """A rubber stamp: ``text`` in tracked capitals inside a double outline,
    in the stamp colour, turned by ``angle`` degrees.

    The stamp is built centred on ``(0, 0)``; ``shift`` places it.

    Parameters
    ----------
    text : str
        The stamped word or code.
    fontsize : float, optional
        Size of the lettering in points.
    angle : float, optional
        Rotation in degrees counterclockwise.
    color : str, optional
        Ink of the stamp (palette name or hex).
    """

    def __init__(
        self,
        text: str,
        *,
        fontsize: float = 16.0,
        angle: float = -6.0,
        color: str = "manila.stamp",
        **group_kwargs,
    ) -> None:
        super().__init__(**group_kwargs)
        self.text = text
        self.fontsize = fontsize
        self.color = color
        self.take_children(self.build())
        if angle:
            self.rotate(angle, pivot=(0.0, 0.0))
        self.set_opacity(0.88)

    def build(self) -> list[Element]:
        tracking = 0.08
        width = len(_plain(self.text)) * _advance(_LABEL_FONT, self.fontsize, tracking)
        cap = mono_metrics(_LABEL_FONT, self.fontsize, "regular")[1]
        inner_w, inner_h = width + 0.5, cap + 0.42
        outer = 0.09
        return [
            Rectangle(
                inner_w + 2 * outer,
                inner_h + 2 * outer,
                fill_opacity=0,
                stroke_color=self.color,
                stroke_width=0.055,
            ),
            Rectangle(
                inner_w,
                inner_h,
                fill_opacity=0,
                stroke_color=self.color,
                stroke_width=0.02,
            ),
            Text(
                self.text,
                case="upper",
                font=_LABEL_FONT,
                fontsize=self.fontsize,
                weight=700,
                letter_spacing=tracking,
                fill_color=self.color,
                pos=(tracking * self.fontsize * _PT_TO_CM / 2, 0.0),
            ),
        ]


class BarChart(Group):
    """A bar chart drawn with plain rectangles: one bar per entry of ``data``,
    its value typed above it and its label in tracked capitals below the
    baseline, over dotted guide lines.

    Built in a local frame whose origin is the chart's top-left corner.

    Parameters
    ----------
    data : dict
        Label to value, in drawing order.
    width, height : float
        Extent of the whole chart in cm, labels included.
    highlight : str or list of str, optional
        Labels whose bars take the stamp colour.
    unit : str, optional
        Suffix of the typed values.
    max_value : float, optional
        Value at the top guide line; the largest value when omitted.
    """

    def __init__(
        self,
        data: dict[str, float],
        *,
        width: float,
        height: float,
        highlight: str | list[str] | None = None,
        unit: str = "",
        max_value: float | None = None,
        **group_kwargs,
    ) -> None:
        if not data:
            raise ValueError("add bar chart: the data mapping is empty")
        super().__init__(**group_kwargs)
        self.data = dict(data)
        self.width = width
        self.height = height
        self.highlight = (
            {highlight} if isinstance(highlight, str) else set(highlight or ())
        )
        unknown = sorted(self.highlight - set(self.data))
        if unknown:
            raise ValueError(
                f"add bar chart: highlight {', '.join(map(repr, unknown))} is not "
                f"a label of the data; labels: {', '.join(map(repr, self.data))}"
            )
        self.unit = unit
        self.max_value = max(self.data.values()) if max_value is None else max_value
        self.take_children(self.build())

    def build(self) -> list[Element]:
        value_font, value_size = "Courier Prime", 7.5
        label_size = 5.5
        value_cap = mono_metrics(value_font, value_size, "regular")[1]
        label_cap = mono_metrics(_LABEL_FONT, label_size, "regular")[1]
        top_room = value_cap + 0.15
        baseline = -self.height + label_cap + 0.2
        plot_height = -top_room - baseline
        slot = self.width / len(self.data)
        bar_width = 0.46 * slot

        members: list[Element] = []
        for fraction in (0.25, 0.5, 0.75, 1.0):
            y = baseline + fraction * plot_height
            members.append(
                Line(
                    (0.0, y),
                    (self.width, y),
                    stroke_color="manila.faded_ink",
                    stroke_width=0.012,
                    stroke_dash="dotted",
                )
            )
        for index, (label, value) in enumerate(self.data.items()):
            x = slot * (index + 0.5)
            bar_height = max(value / self.max_value, 0.0) * plot_height
            color = "manila.stamp" if label in self.highlight else "manila.ink"
            members.append(
                Rectangle(
                    bar_width,
                    bar_height,
                    pos=(x, baseline),
                    anchor="bottom-center",
                    fill_color=color,
                )
            )
            members.append(
                Text(
                    f"{value:g}{self.unit}",
                    font=value_font,
                    fontsize=value_size,
                    weight=700,
                    fill_color=color,
                    pos=(x, baseline + bar_height + 0.1),
                    anchor="bottom-center",
                )
            )
            members.append(
                Text(
                    label,
                    case="upper",
                    font=_LABEL_FONT,
                    fontsize=label_size,
                    weight=700,
                    letter_spacing=_TAB_TRACKING,
                    fill_color="manila.ink",
                    pos=(x, baseline - 0.14),
                    anchor="top-center",
                )
            )
        members.append(_hrule(0.0, self.width, baseline + 0.015, 0.03))
        return members


class FormTable(Table):
    """A :class:`Table` set as a ruled form: each header cell is a label tab
    as wide as its text and its padding, flush with the side of its column the
    column's alignment names; every other fill is the table's own.

    The tabs take ``header_bg_color``; with none set the header row has no
    fill.
    """

    def build_fills(self) -> list[Element]:
        if not self.header or self.header_bg_color is None:
            return super().build_fills()
        header_bg_color = self.header_bg_color
        self.header_bg_color = None
        members = super().build_fills()
        self.header_bg_color = header_bg_color
        height = self.row_edges[0] - self.row_edges[1]
        for column, cell in enumerate(self.cells[0]):
            if cell is None:
                continue
            left, right = self.column_edges[column], self.column_edges[column + 1]
            width = cell.get_width() + 2 * self.padding_x
            fraction = {"left": 0.0, "center": 0.5, "right": 1.0}[
                self.column_align[column]
            ]
            tab = Rectangle(
                width,
                height,
                fill_color=header_bg_color,
                pos=(left + fraction * (right - left - width), 0.0),
                anchor="top-left",
            )
            members.append(tab)
            self.reveal_segments[self.row_segments[0]].append(tab)
        return members


@dataclass(frozen=True)
class _FormFrame:
    """Edges of the printed form on the slide, in cm."""

    left: float
    right: float
    top: float
    bottom: float
    strip_bottom: float  # foot of the metadata strip
    band_bottom: float  # foot of the title band
    body_top: float
    footer_top: float
    body_bottom: float


# --- Template ---------------------------------------------------------------
class PresentationTemplate(PresentationTemplateBase):
    margin_x = 0.8  # paper left and right of the frame
    margin_y = 0.5  # paper above and below the frame
    strip_height = 0.5  # metadata strip and footer strip
    title_band_height = 1.1
    code_cell_width = 3.0  # title-band cell holding the file code
    cell_padding = 0.3
    cover_side_width = 4.4  # right column of the cover
    section_number_width = 4.6  # left column of a section sheet
    section_label_length = 24  # characters of the section name in the top strip
    fonts = ["Courier Prime", "Martian Mono"]
    directive_properties = {
        "header_fields": "fields of the top strip, a mapping of label to value",
        "footer_fields": "fields of the footer line, one text or a list of them",
        "stamp": "the file code, stamped on the cover and typed beside every title",
        "section": "open a section sheet and set the running section of the top strip",
    }

    commands = {
        "cell_grid": "ruled, labelled form cells of a region, each a region",
        "add_key_figure": "a key figure: a large value beside its label and caption",
        "add_bar_chart": "a bar chart of the data",
        "add_stamp": "a stamp of a text over the slide",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "manila.paper": "#E8DDBF",
                "manila.paper_fleck": "#A8966E",
                "manila.ink": "#1E2456",
                "manila.faded_ink": "#5D6087",
                "manila.stamp": "#B53A2A",
                "manila.tab_text": "#F0E8D2",
                "black": "#1E2456",
                "darkest_gray": "#2C3262",
                "darker_gray": "#3D426E",
                "dark_gray": "#5D6087",
                "gray": "#9A958F",
                "lighter_gray": "#D4C8A6",
                "lightest_gray": "#DFD2AE",
                "white": "#F3ECD8",
                "red": "#B53A2A",
            }
        )

        config.set_multiple(
            {
                "text.font": "Courier Prime",
                "text.fontsize": 10.0,
                "title.font": _LABEL_FONT,
                "title.fontweight": 700,
                "title.fontsize": 18.0,
                "subtitle.font": "Courier Prime",
                "subtitle.fontsize": 8.5,
                "subtitle.color": "dark_gray",
                "h3.font": _LABEL_FONT,
                "h3.fontsize": 11.0,
                "h4.font": _LABEL_FONT,
                "h4.fontsize": 10.0,
                "h5.font": _LABEL_FONT,
                "h5.fontsize": 9.0,
                "h6.font": _LABEL_FONT,
                "h6.fontsize": 9.0,
                "cover.title.font": _LABEL_FONT,
                "cover.title.fontweight": 700,
                "cover.title.fontsize": 30.0,
                "cover.subtitle.font": "Courier Prime",
                "cover.subtitle.fontweight": "bold",
                "cover.subtitle.fontsize": 13.0,
                "cover.author.font": "Courier Prime",
                "cover.author.fontsize": 11.0,
                "list.bullet.symbols": ["square", "dash", "checkbox"],
                "table.header_font": _LABEL_FONT,
                "table.header_bg_color": "manila.ink",
                "table.header_color": "manila.tab_text",
                "table.rules": "grid",
                "table.rule_color": "manila.ink",
                "table.outer_rule_width": 0.03,
                "table.inner_rule_width": _THIN_RULE,
                "table.padding_x": 0.22,
                "table.padding_y": 0.13,
                "text.line_gap": 0.17,
                "region.content.arrange_gap": 0.3,
                "title.fit_min_scale": 0.5,
                "footer.font": "Courier Prime",
                "footer.fontsize": 7.5,
                "manila.figure.fontsize": 30.0,
                "manila.figure.value_width": 4.6,
                "manila.bar_chart.height": 3.4,
            }
        )
        self.bullet_symbols["checkbox"] = _bullet_checkbox
        self.bullet_symbols["checkbox_checked"] = _bullet_checkbox_checked

        self._header_fields: tuple[tuple[str, str], ...] = ()
        self._footer_fields: tuple[str, ...] = ()
        self._stamp: str | None = None
        self._section: str | None = None
        self._section_number = 0
        self._document_title: str | None = None

    def setup_layout(self) -> None:
        frame = self._frame()
        pad = self.cell_padding
        self.layout.add(
            "body",
            Region.from_vertices(
                (frame.left, frame.body_top),
                (frame.right, frame.body_bottom),
                anchor="top-left",
                arrange_gap=config.get("region.content.arrange_gap"),
            ),
        )
        _set_box(
            self.layout.get("content"),
            frame.left + pad,
            frame.body_top - pad,
            frame.right - pad,
            frame.body_bottom + pad,
        )
        _set_box(
            self.layout.get("title"),
            frame.left + pad,
            frame.strip_bottom - 0.11,
            frame.right - pad,
            frame.band_bottom + 0.11,
        ).set_arrange_gap(0.18)
        _set_box(
            self.layout.get("footer"),
            frame.left + pad,
            frame.footer_top,
            frame.right - pad,
            frame.bottom,
        )

    def _frame(self) -> _FormFrame:
        """Return the edges of the form on the current slide size."""
        return _form_frame(
            config.slide_width,
            config.slide_height,
            self.margin_x,
            self.margin_y,
            self.strip_height,
            self.title_band_height,
        )

    # --- Directives ---------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Record the form fields, the file code and the running section,
        open a section sheet on ``section:``, then run the base handling.
        """
        header_fields = directive.get("header_fields")
        if header_fields is not None:
            if not isinstance(header_fields, dict):
                raise ValueError(
                    "'header_fields' takes a mapping of label to value, e.g. "
                    '{"Meeting": "#014", "Date": "12.03.2026"}; got '
                    f"{header_fields!r}"
                )
            self._header_fields = tuple(
                (str(label), str(value)) for label, value in header_fields.items()
            )
        footer_fields = directive.get("footer_fields")
        if footer_fields is not None:
            if isinstance(footer_fields, (list, tuple)):
                self._footer_fields = tuple(str(field) for field in footer_fields)
            else:
                self._footer_fields = (str(footer_fields),)
        stamp = directive.get("stamp")
        if stamp is not None:
            self._stamp = str(stamp)
        section = directive.get("section")
        if section is not None:
            self._section = str(section)
            self._section_number += 1
            self._add_section_sheet()
        super().on_directive(directive)

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return the form drawn behind the current slide."""
        is_cover = self.current_slide.is_cover
        return self._backdrop(
            is_cover,
            self._header_fields,
            self._section_label(),
            None if is_cover else self._stamp,
        )

    def _section_label(self) -> str | None:
        """Return the running section as the top strip prints it: its number
        and its name, cut to ``section_label_length`` characters.
        """
        if self._section is None:
            return None
        name = _plain(self._section)
        if len(name) > self.section_label_length:
            name = name[: self.section_label_length - 1].rstrip() + "\u2026"
        return f"{self._section_number:02d} {name}"

    @functools.cache
    def _backdrop(
        self,
        is_cover: bool,
        header_fields: tuple[tuple[str, str], ...],
        section_label: str | None,
        stamp: str | None,
    ) -> Group:
        """Return the paper and the printed form: the frame, the metadata
        strip, and on a sheet the title band and the footer rules.
        """
        W, H = config.slide_width, config.slide_height
        frame = self._frame()
        group = Group()
        group.add(
            Rectangle(
                W, H, pos=(-W / 2, H / 2), anchor="top-left", fill_color="manila.paper"
            )
        )
        for el in _paper_flecks(W, H):
            group.add(el)

        pieces = [
            _hrule(frame.left, frame.right + _FRAME_RULE / 2, frame.top, _FRAME_RULE),
            _hrule(
                frame.left,
                frame.right + _FRAME_RULE / 2,
                frame.bottom + _FRAME_RULE,
                _FRAME_RULE,
            ),
            _vrule(frame.right, frame.bottom, frame.top, _FRAME_RULE),
        ]
        pieces += self._field_strip(header_fields, section_label, frame)
        if is_cover:
            pieces += _double_rule(
                frame.left, frame.right, frame.strip_bottom, downward=True
            )
        else:
            pieces.append(
                _hrule(
                    frame.left,
                    frame.right,
                    frame.strip_bottom + _THIN_RULE / 2,
                    _THIN_RULE,
                )
            )
            pieces += _double_rule(
                frame.left, frame.right, frame.band_bottom, downward=True
            )
            pieces += _double_rule(
                frame.left, frame.right, frame.footer_top, downward=False
            )
            if stamp is not None:
                split = frame.right - self.code_cell_width
                pieces.append(
                    _vrule(split, frame.band_bottom, frame.strip_bottom, _THIN_RULE)
                )
                code = f"[{stamp}]"
                fontsize = min(
                    20.0,
                    (self.code_cell_width - 0.6)
                    / (len(code) * _advance(_LABEL_FONT, 10.0) / 10.0),
                )
                pieces.append(
                    Text(
                        code,
                        font=_LABEL_FONT,
                        fontsize=fontsize,
                        weight=300,
                        fill_color="manila.stamp",
                        pos=(
                            (split + frame.right) / 2,
                            (frame.strip_bottom + frame.band_bottom) / 2,
                        ),
                    )
                )
        for piece in pieces:
            group.add(piece)
        return group

    def _field_strip(
        self,
        fields: tuple[tuple[str, str], ...],
        section_label: str | None,
        frame: _FormFrame,
    ) -> list[Element]:
        """Return the metadata strip: one label and value per field, divided by
        rules, and the running section flush right.
        """
        label_size, value_size = 5.5, 7.5
        label_advance = _advance(_LABEL_FONT, label_size, 0.1)
        value_advance = _advance("Courier Prime", value_size)
        y = (frame.top + frame.strip_bottom) / 2
        pad = self.cell_padding

        def label(text: str, x: float) -> Text:
            return Text(
                text,
                case="upper",
                font=_LABEL_FONT,
                fontsize=label_size,
                letter_spacing=0.1,
                fill_color="manila.faded_ink",
                pos=(x, y),
                anchor="center-left",
            )

        def value(text: str, x: float) -> Text:
            return Text(
                text,
                font="Courier Prime",
                fontsize=value_size,
                weight=700,
                fill_color="manila.ink",
                pos=(x, y),
                anchor="center-left",
            )

        elements: list[Element] = []
        x = frame.left + pad
        for index, (name, text) in enumerate(fields):
            if index:
                elements.append(
                    _vrule(x - pad, frame.strip_bottom, frame.top, _THIN_RULE)
                )
            elements.append(label(name, x))
            x += len(name) * label_advance + 0.12
            elements.append(value(text, x))
            x += len(text) * value_advance + 2 * pad
        if section_label is not None:
            word = "Section"
            width = (
                len(word) * label_advance + 0.12 + len(section_label) * value_advance
            )
            x = frame.right - pad - width
            elements.append(_vrule(x - pad, frame.strip_bottom, frame.top, _THIN_RULE))
            elements.append(label(word, x))
            elements.append(value(section_label, x + len(word) * label_advance + 0.12))
        return elements

    # --- Cover and section sheets -------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover as a form: the title, the stamped file code, the
        subtitle, the date and the author, each in a labelled cell.
        """
        self._document_title = title
        frame = self._frame()
        pad = self.cell_padding
        _, tab_height = _tab_size("A")
        top = frame.strip_bottom - _DOUBLE_RULE_DEPTH
        bottom = frame.bottom + _FRAME_RULE
        y1 = top - 0.48 * (top - bottom)
        y2 = y1 - 0.29 * (top - bottom)
        split = frame.right - self.cover_side_width

        elements: list[Element] = [
            _hrule(frame.left, frame.right, y1 + _THIN_RULE / 2, _THIN_RULE),
            _hrule(frame.left, frame.right, y2 + _THIN_RULE / 2, _THIN_RULE),
            _vrule(split, y2, top, _THIN_RULE),
        ]
        for label, corner in (
            ("Subject", (frame.left, top)),
            ("File code", (split + _THIN_RULE / 2, top)),
            ("Summary", (frame.left, y1 - _THIN_RULE / 2)),
            ("Date", (split + _THIN_RULE / 2, y1 - _THIN_RULE / 2)),
            ("Prepared by", (frame.left, y2 - _THIN_RULE / 2)),
        ):
            elements += _label_tab(label, corner)

        title_width = split - frame.left - 2 * pad
        title_el = Text(
            title,
            case="upper",
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            max_width=title_width,
            line_gap=0.22,
            pos=(frame.left + pad, y1 + pad + 0.05),
            anchor="bottom-left",
        )
        self.fit_text_height([title_el], top - y1 - tab_height - 2 * pad - 0.05, 0.4)
        elements.append(title_el)
        if self._stamp is not None:
            code = f"[{self._stamp}]"
            fontsize = min(
                24.0,
                (self.cover_side_width - 1.6)
                / (len(code) * _advance(_LABEL_FONT, 10.0, 0.08) / 10.0),
            )
            stamp = Stamp(code, fontsize=fontsize, angle=-7.0)
            stamp.shift(((split + frame.right) / 2, (top - tab_height + y1) / 2))
            elements.append(stamp)

        subtitle = props.get("subtitle")
        if subtitle:
            subtitle_el = Text(
                _stacked_lines(subtitle),
                font=config.get("cover.subtitle.font"),
                fontsize=config.get("cover.subtitle.fontsize"),
                weight=config.get("cover.subtitle.fontweight"),
                style="italic",
                fill_color=config.get("cover.subtitle.color"),
                max_width=title_width,
                line_gap=0.15,
                pos=(frame.left + pad, y2 + pad),
                anchor="bottom-left",
            )
            self.fit_text_height([subtitle_el], y1 - y2 - tab_height - 2 * pad, 0.5)
            elements.append(subtitle_el)
        meta_style = {
            "font": config.get("cover.author.font"),
            "fontsize": config.get("cover.author.fontsize"),
            "weight": config.get("cover.author.fontweight"),
            "fill_color": config.get("cover.author.color"),
        }
        date = props.get("date")
        if date:
            elements.append(
                Text(
                    date if isinstance(date, str) else ", ".join(date),
                    max_width=self.cover_side_width - 2 * pad,
                    text_align="right",
                    pos=(frame.right - pad, y2 + pad),
                    anchor="bottom-right",
                    **meta_style,
                )
            )
        author = props.get("author")
        if author:
            author_el = Text(
                _stacked_lines(author),
                max_width=split - frame.left - 2 * pad,
                line_gap=0.14,
                pos=(frame.left + pad, (y2 - tab_height + bottom) / 2),
                anchor="center-left",
                **meta_style,
            )
            self.fit_text_height([author_el], y2 - bottom - tab_height - 2 * pad, 0.6)
            elements.append(author_el)
        logos = props.get("logos")
        if logos is not None:
            cell = Region.from_vertices(
                (split, y2 - pad), (frame.right - pad, bottom + pad)
            )
            elements += self.cover_logos(logos, cell)

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    def _add_section_sheet(self) -> None:
        """Build a section sheet: the section number in a narrow cell, the
        section name beside it over a typed reference to the next sheet.
        """
        self.new_slide(is_cover=True)
        frame = self._frame()
        pad = self.cell_padding
        top = frame.strip_bottom - _DOUBLE_RULE_DEPTH
        bottom = frame.bottom + _FRAME_RULE
        split = frame.left + self.section_number_width
        name_width = frame.right - split - 2 * pad

        elements: list[Element] = [_vrule(split, bottom, top, _THIN_RULE)]
        elements += _label_tab("Section", (frame.left, top))
        elements += _label_tab("Heading", (split + _THIN_RULE / 2, top))
        if self._document_title is not None:
            elements.append(
                Text(
                    f"Re: {self._document_title}",
                    font="Courier Prime",
                    fontsize=10.0,
                    fill_color="manila.faded_ink",
                    max_width=name_width,
                    pos=(split + pad, top - _tab_size("A")[1] - 0.3),
                    anchor="top-left",
                )
            )
        elements.append(
            Text(
                f"{self._section_number:02d}",
                font=_LABEL_FONT,
                fontsize=92.0,
                weight=300,
                fill_color="manila.ink",
                pos=(frame.left + pad, bottom + pad + 0.1),
                anchor="bottom-left",
            )
        )
        line_y = bottom + pad + 0.62
        elements.append(
            Line(
                (split + pad, line_y),
                (frame.right - pad, line_y),
                stroke_color="manila.faded_ink",
                stroke_width=0.02,
                stroke_dash="dotted",
            )
        )
        name = Text(
            self._section,
            case="upper",
            font=_LABEL_FONT,
            fontsize=26.0,
            weight=700,
            fill_color="manila.ink",
            max_width=name_width,
            line_gap=0.22,
            pos=(split + pad, line_y + 0.32),
            anchor="bottom-left",
        )
        self.fit_text_height([name], 2.0, 0.45)
        elements.append(name)
        next_sheet = self.slide_counter + 1
        if self.total_slides is None or next_sheet <= self.total_slides:
            elements.append(
                Text(
                    f"Continues on sheet {next_sheet:03d}.",
                    font="Courier Prime",
                    fontsize=9.0,
                    style="italic",
                    fill_color="manila.faded_ink",
                    pos=(split + pad, bottom + pad + 0.1),
                    anchor="bottom-left",
                )
            )
        self.current_slide.add(Group(children=elements))
        self.end_slide()

    # --- Title and footer ---------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title: tracked capitals in the title band
        beside the file code, the subtitle typed under it in italics.
        """
        slide = self.current_slide
        title_region = self.layout.get("title")
        width = config.get("title.max_width")
        if width is None:
            width = title_region.width
            if self._stamp is not None:
                width -= self.code_cell_width
        members = Group()

        if slide.title is not None:
            title = Text(
                slide.title,
                case="upper",
                font=config.get("title.font"),
                fontsize=config.get("title.fontsize"),
                weight=config.get("title.fontweight"),
                fill_color=config.get("title.color"),
                letter_spacing=0.03,
                max_width=width,
                line_gap=0.12,
            )
            title_region.add(title)
            members.add(title)

        if slide.subtitle is not None:
            subtitle = Text(
                slide.subtitle,
                font=config.get("subtitle.font"),
                fontsize=config.get("subtitle.fontsize"),
                weight=config.get("subtitle.fontweight"),
                style="italic",
                fill_color=config.get("subtitle.color"),
                max_width=config.get("subtitle.max_width") or width,
            )
            title_region.add(subtitle)
            members.add(subtitle)

        slide.add(members)
        return members

    def add_footer(self, show_total: bool = False) -> Group:
        """Build the footer line: the footer fields divided by bars, and the
        sheet number flush right.
        """
        footer_region = self.layout.get("footer")
        number = self.current_slide.number
        if show_total and self.total_slides is None:
            raise ValueError(
                "add_footer(show_total=True) needs a declared total in the presentation"
            )
        label = f"{number:03d}"
        if show_total:
            label += f" / {self.total_slides:03d}"
        style = {
            "font": config.get("footer.font"),
            "fontsize": config.get("footer.fontsize"),
            "fill_color": config.get("footer.color"),
        }
        members = Group()
        if self._footer_fields:
            members.add(
                Text(
                    "  |  ".join(self._footer_fields),
                    weight=config.get("footer.fontweight"),
                    pos=footer_region.get_anchor_point("center-left"),
                    anchor="center-left",
                    **style,
                )
            )
        number_el = Text(
            label,
            weight=700,
            pos=footer_region.get_anchor_point("center-right"),
            anchor="center-right",
            **style,
        )
        members.add(number_el)
        number_width = len(label) * _advance(style["font"], style["fontsize"])
        members.add(
            Text(
                "Sheet",
                case="upper",
                font=_LABEL_FONT,
                fontsize=5.5,
                letter_spacing=0.1,
                fill_color="manila.faded_ink",
                pos=footer_region.get_anchor_point("center-right")
                - (number_width + 0.15, 0),
                anchor="center-right",
            )
        )
        return members

    # --- Lists and tables -----------------------------------------------------
    def add_bullet_list(self, block: BulletList) -> None:
        """Render a bullet list; an item opening with ``[ ]`` or ``[x]`` takes
        an empty or a checked box for its bullet.
        """
        self.list_level += 1
        for item in block.items:
            checked, item = _checkbox_state(item)
            symbol = None
            if checked is not None:
                symbol = "checkbox_checked" if checked else "checkbox"
            self.add_list_item(item, symbol=symbol)
        self.list_level -= 1

    def add_table(
        self,
        rows: list | str,
        options: str = "",
        region: str = "active",
        **table_kwargs,
    ) -> Table:
        """Create a :class:`FormTable` and add it to a region and the slide.

        ``options`` is a table fence's verbatim property text; see
        :meth:`resolve_table_options`.
        """
        target_region, kwargs = self.resolve_table_options(
            options, region, table_kwargs, FormTable
        )
        el = FormTable(rows, **kwargs)
        el.indent = self.content_indent
        self.current_slide.add(el)
        target_region.add(el)
        return el

    # --- Form commands ------------------------------------------------------
    def cell_grid(
        self,
        template: list[list[str]],
        region: str = "body",
        *,
        labels: dict[str, str | None] | None = None,
        width_ratios: list[float] | None = None,
        height_ratios: list[float] | None = None,
        anchors: dict[str, str] | None = None,
    ) -> dict[str, Region]:
        """Split a region into ruled form cells, each labelled in a tab at its
        top-left corner, and register each cell in the layout.

        ``template``, ``width_ratios`` and ``height_ratios`` follow
        :meth:`create_grid`; ``region`` defaults to the whole body of the form,
        rule to rule. A cell's tab carries its name in capitals, or the entry
        of ``labels`` for it; an entry of ``None`` or ``""`` leaves the cell
        without a tab. Each cell region is padded inside its rules and below
        its tab. ``anchors`` maps a cell name to the anchor its content sits at.
        """
        labels = labels or {}
        unknown = sorted(set(labels) - {name for row in template for name in row})
        if unknown:
            raise ValueError(
                f"cell grid: labels for {', '.join(map(repr, unknown))}, which "
                "the template does not name"
            )
        target = self.layout.get(region)
        cells = target.grid(
            template, width_ratios=width_ratios, height_ratios=height_ratios
        )
        pad = self.cell_padding
        right_edge, bottom_edge = target.right.x, target.bottom.y
        drawn = Group()
        for name, cell in cells.items():
            left, right = cell.left.x, cell.right.x
            top, bottom = cell.top.y, cell.bottom.y
            if right < right_edge - 1e-6:
                drawn.add(_vrule(right, bottom, top, _THIN_RULE))
            if bottom > bottom_edge + 1e-6:
                drawn.add(_hrule(left, right, bottom + _THIN_RULE / 2, _THIN_RULE))
            label = labels.get(name, name.replace("_", " "))
            top_pad = pad
            if label:
                tab = _label_tab(label, (left + _THIN_RULE / 2, top - _THIN_RULE / 2))
                for el in tab:
                    drawn.add(el)
                top_pad = _tab_size(label)[1] + 0.22
            cell.adjust_borders(left=-pad, right=-pad, top=-top_pad, bottom=-pad)
            if anchors is not None and name in anchors:
                cell.set_anchor(anchors[name])
            self.layout.add(name, cell)
        self.current_slide.add(drawn)
        return cells

    def add_key_figure(
        self,
        value: str,
        label: str,
        caption: str | None = None,
        region: str = "active",
        *,
        fontsize: float | None = None,
        value_width: float | None = None,
    ) -> Group:
        """Add a key figure: ``value`` in large type, and beside it ``label`` in
        capitals over an optional ``caption``.

        The label column starts ``value_width`` cm from the left edge (the
        ``manila.figure.value_width`` config value by default), so figures
        stacked one under another share it. ``fontsize`` defaults to
        ``manila.figure.fontsize``.
        """
        target_region = self.resolve_region(region)
        fontsize = (
            config.get("manila.figure.fontsize") if fontsize is None else fontsize
        )
        value_width = (
            config.get("manila.figure.value_width")
            if value_width is None
            else value_width
        )
        indent = self.content_indent
        caption_width = target_region.width - indent - value_width
        members = Group()
        members.add(
            Text(
                value,
                font=_LABEL_FONT,
                fontsize=fontsize,
                weight=700,
                fill_color="manila.ink",
                pos=(0.0, 0.0),
                anchor="center-left",
            )
        )
        label_el = Text(
            label,
            case="upper",
            font=_LABEL_FONT,
            fontsize=11.0,
            weight=700,
            letter_spacing=0.04,
            fill_color="manila.ink",
            max_width=caption_width,
            pos=(value_width, 0.1 if caption else 0.0),
            anchor="bottom-left" if caption else "center-left",
        )
        members.add(label_el)
        if caption:
            members.add(
                Text(
                    caption,
                    max_width=caption_width,
                    line_gap=0.12,
                    pos=(value_width, -0.12),
                    anchor="top-left",
                )
            )
        members.indent = indent
        self.current_slide.add(members)
        target_region.add(members)
        return members

    def add_bar_chart(
        self,
        data: dict[str, float],
        region: str = "active",
        *,
        width: float | None = None,
        height: float | None = None,
        **chart_kwargs,
    ) -> BarChart:
        """Add a :class:`BarChart` of ``data`` to a region and the slide.

        ``width`` defaults to the region's width less the ambient indent,
        ``height`` to ``manila.bar_chart.height``; the other keywords go to
        :class:`BarChart` (``highlight``, ``unit``, ``max_value``).
        """
        target_region = self.resolve_region(region)
        indent = self.content_indent
        chart = BarChart(
            data,
            width=target_region.width - indent if width is None else width,
            height=config.get("manila.bar_chart.height") if height is None else height,
            **chart_kwargs,
        )
        chart.indent = indent
        self.current_slide.add(chart)
        target_region.add(chart)
        return chart

    def add_stamp(
        self,
        text: str,
        pos: VecLike = (0.0, 0.0),
        *,
        angle: float = -8.0,
        fontsize: float = 16.0,
    ) -> Stamp:
        """Add a :class:`Stamp` of ``text`` centred on ``pos``, over the slide."""
        stamp = Stamp(text, fontsize=fontsize, angle=angle, z_order=10)
        stamp.shift(pos)
        self.current_slide.add(stamp)
        return stamp


@functools.cache
def _form_frame(
    width: float,
    height: float,
    margin_x: float,
    margin_y: float,
    strip_height: float,
    title_band_height: float,
) -> _FormFrame:
    """Return the edges of the form on a ``width`` x ``height`` slide."""
    top = height / 2 - margin_y
    bottom = -height / 2 + margin_y
    strip_bottom = top - strip_height
    band_bottom = strip_bottom - title_band_height
    footer_top = bottom + strip_height
    return _FormFrame(
        left=-width / 2 + margin_x,
        right=width / 2 - margin_x,
        top=top,
        bottom=bottom,
        strip_bottom=strip_bottom,
        band_bottom=band_bottom,
        body_top=band_bottom - _DOUBLE_RULE_DEPTH,
        footer_top=footer_top,
        body_bottom=footer_top + _DOUBLE_RULE_DEPTH,
    )


def _stacked_lines(value: str | list[str]) -> str:
    """Return a cover property as text, one line per item of a list."""
    return value if isinstance(value, str) else "\\\n".join(value)


def _set_box(
    region: Region, left: float, top: float, right: float, bottom: float
) -> Region:
    """Move and resize ``region`` onto the box with the given edges."""
    return (
        region.set_center(((left + right) / 2, (top + bottom) / 2))
        .set_width(right - left)
        .set_height(top - bottom)
    )


def _paper_flecks(width: float, height: float) -> list[Element]:
    """Return the specks and short fibres of the manila paper."""
    rng = np.random.default_rng(11)
    elements: list[Element] = []
    for x, y, radius in zip(
        rng.uniform(-width / 2, width / 2, 46),
        rng.uniform(-height / 2, height / 2, 46),
        rng.uniform(0.006, 0.02, 46),
    ):
        elements.append(
            Circle(
                float(radius),
                pos=(float(x), float(y)),
                fill_color="manila.paper_fleck",
                fill_opacity=0.45,
            )
        )
    for x, y, length, turn in zip(
        rng.uniform(-width / 2, width / 2, 14),
        rng.uniform(-height / 2, height / 2, 14),
        rng.uniform(0.12, 0.35, 14),
        rng.uniform(0, np.pi, 14),
    ):
        dx, dy = length * np.cos(turn) / 2, length * np.sin(turn) / 2
        elements.append(
            Line(
                (float(x - dx), float(y - dy)),
                (float(x + dx), float(y + dy)),
                stroke_color="manila.paper_fleck",
                stroke_width=0.008,
                stroke_opacity=0.5,
            )
        )
    return elements
