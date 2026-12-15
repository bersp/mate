"""Table element: rows of cells rendered as mate primitives.

A :class:`Table` is a :class:`~mate.elements.group.Group` holding one
:class:`~mate.elements.text.Text` per cell, the
:class:`~mate.elements.shapes.Rectangle` fills behind them and the
:class:`~mate.elements.shapes.Line` rules between them. The backend receives
plain text and shapes.

Construction runs in two phases. ``__init__`` resolves the options, reads the
rows into cell :class:`Text` elements and sizes the columns and the rows from
their measured boxes, then hands off to :meth:`Table.build`, which owns every
element the table draws. A subclass overrides ``build``, or one of the three
methods it is made of, to give the table another look.
"""

from __future__ import annotations

import re
from typing import Literal

from ..config import config
from ..core.element import Anchor, Element, HAlign, Placement, measure_all
from ..core.registry import IDKey
from .code import corner
from .group import Group
from .shapes import Line, Rectangle
from .text import Text

Rules = Literal["horizontal", "rows", "grid", "none"]
VAlign = Literal["top", "center", "bottom"]

_RULES = ("horizontal", "rows", "grid", "none")
_COLUMN_ALIGNS = ("left", "center", "right")

# Fraction of a row's free height left above a cell.
_VERTICAL_ALIGN_FRACTION = {"top": 0.0, "center": 0.5, "bottom": 1.0}

# The anchor of a cell's text and the fraction of the cell's inner width its
# anchor point sits at, per column alignment.
_CELL_ANCHOR = {
    "left": ("top-left", 0.0),
    "center": ("top-center", 0.5),
    "right": ("top-right", 1.0),
}

# The line that opens a reveal step between two rows.
_REVEAL = "||"

# One cell of a delimiter row: dashes, with a colon at an aligned end.
_DELIMITER_CELL_RE = re.compile(r"(:?)-+(:?)")
_DELIMITER_ALIGN = {
    (":", ""): "left",
    (":", ":"): "center",
    ("", ":"): "right",
    ("", ""): None,
}

# A column wider than its room by less than this fits.
_FIT_TOLERANCE = 0.001  # cm


def _split_row(line: str) -> list[str]:
    r"""Split one pipe-table ``line`` into its cell texts.

    The line opens with ``|`` and a single ``|`` closes each cell; the last
    cell may be left open. A ``||`` is a reveal marker of the cell it sits in,
    ``\|`` and ``\||`` are literal pipes, and a pipe inside a ``code`` or
    ``$math$`` span belongs to the span.
    """
    cells: list[str] = []
    buf: list[str] = []
    i, n = 1, len(line)
    while i < n:
        c = line[i]
        if c == "\\":
            end = i + 3 if line.startswith(_REVEAL, i + 1) else i + 2
            buf.append(line[i:end])
            i = end
        elif c in "`$":
            j = i
            while j < n and line[j] == c:
                j += 1
            close = line.find(line[i:j], j)
            end = n if close == -1 else close + (j - i)
            buf.append(line[i:end])
            i = end
        elif line.startswith(_REVEAL, i):
            buf.append(_REVEAL)
            i += 2
        elif c == "|":
            cells.append("".join(buf).strip())
            buf = []
            i += 1
        else:
            buf.append(c)
            i += 1
    last = "".join(buf).strip()
    if last:
        cells.append(last)
    return cells


def _scan_pipe_table(source: str) -> tuple[list, list[HAlign | None]]:
    """Scan a Markdown pipe table into its rows and its column alignments.

    ``source`` is a header row, a delimiter row and the body rows, each on a
    line starting with ``|``. A line holding only ``||`` after the delimiter
    row is a reveal marker and comes out as the string ``"||"`` among the
    rows. Each delimiter cell gives its column's alignment: ``:--`` left,
    ``:-:`` center, ``--:`` right, ``---`` none. Returns ``(rows,
    alignments)``, a row being the list of its cell texts.
    """
    lines = [line.strip() for line in source.strip().split("\n")]
    for line in lines:
        if not line.startswith("|"):
            found = repr(line) if line else "a blank line" if source.strip() else "none"
            raise ValueError(
                "a table is one run of lines starting with '|' (a header row, "
                f"a delimiter row, then the body rows), got {found}"
            )
    if len(lines) < 2 or _REVEAL in lines[:2]:
        raise ValueError(
            "a table opens with a header row and a delimiter row such as "
            f"'|:--|:-:|--:|', got {source.strip()!r}"
        )
    header = _split_row(lines[0])
    alignments: list[HAlign | None] = []
    for cell in _split_row(lines[1]):
        match = _DELIMITER_CELL_RE.fullmatch(cell)
        if match is None:
            raise ValueError(
                f"malformed table delimiter row {lines[1]!r}: each cell is "
                "dashes with an optional ':' at either end ('---', ':--', "
                f"':-:', '--:'), got {cell!r}"
            )
        alignments.append(_DELIMITER_ALIGN[match.groups()])
    if len(alignments) != len(header):
        raise ValueError(
            f"the table delimiter row {lines[1]!r} has {len(alignments)} "
            f"cells, the header row {lines[0]!r} has {len(header)}"
        )
    rows: list = [header]
    for line in lines[2:]:
        rows.append(_REVEAL if line == _REVEAL else _split_row(line))
    return rows, alignments


def _shrink_widest(widths: list[float], total: float) -> list[float]:
    """Return ``widths`` cut down to add up to ``total``.

    The widest columns give way first: every column wider than one common cap
    takes the cap, and the others keep their width.
    """
    remaining = total
    for index, width in enumerate(sorted(widths)):
        cap = remaining / (len(widths) - index)
        if width >= cap:
            return [min(w, cap) for w in widths]
        remaining -= width
    return widths


def _option(value: object, *keys: str) -> object:
    """Return ``value``, or at ``None`` the first config value of ``keys``
    that is set."""
    for key in keys:
        if value is None:
            value = config.get(key)
    return value


class Table(Group):
    r"""Rows of cells set in columns, with rules and fills.

    Each cell is a :class:`~mate.elements.text.Text`, carrying the markup a
    paragraph does: emphasis, inline code, inline math, ``[body][<props>]``
    spans and ``[[<props>]]`` for the whole cell. A column is as wide as its
    widest cell. A table wider than ``width`` or ``max_width`` narrows its
    widest columns, whose cells wrap, and a row is as tall as its tallest
    cell. The first baselines of a row's cells line up.

    A ``"||"`` entry among the rows opens a reveal step: the rows after it
    arrive one step later, each with its fill and the rule above it, while
    the table holds its full size from the start. A ``||`` inside a cell
    splits that cell's text: the part after it arrives one step after the
    cell's row.

    :meth:`build` owns every element the table draws, working from the values
    ``__init__`` leaves on the instance. It is made of :meth:`build_fills`,
    :meth:`build_rules` and :meth:`build_cells`; overriding any of them in a
    subclass restyles the table.

    Parameters
    ----------
    rows : list or str
        The rows, each a list of cells (text with markup, or any value
        ``str`` turns into text), with ``"||"`` entries as reveal markers.
        A string is read as a Markdown pipe table: a header row, a delimiter
        row giving each column's alignment (``:--``, ``:-:``, ``--:``) and
        the body rows, a line holding only ``||`` being a reveal marker.
        Positional.
    column_align : HAlign or list or None, optional
        Horizontal alignment of the cells of each column. A list gives one
        value per column, ``None`` leaving a column to the delimiter row of a
        pipe table; a single value applies to every column the list and the
        delimiter row leave open. ``None`` reads ``table.column_align``.
    widths : list[float] or None, optional
        Relative column widths, one per column. The table then spans
        ``width``, or ``max_width`` when ``width`` is not given. ``None``
        (default) sizes each column to its widest cell.
    width : float or None, optional
        Table width in cm: the columns grow by equal amounts or the widest
        narrow to meet it. ``None`` (default) keeps the natural width.
    max_width : float or None, optional
        Widest the table gets in cm when ``width`` is not given. ``None``
        (default) sets no limit.
    font : str or None, optional
        Font family of the cells. ``None`` reads ``table.font``, then
        ``text.font``.
    fontweight : str or int or None, optional
        Font weight of the cells. ``None`` reads ``table.fontweight``, then
        ``text.fontweight``.
    fontsize : float or None, optional
        Font size in points. ``None`` reads ``table.fontsize``, then
        ``text.fontsize``.
    color : str or None, optional
        Text color (palette name or hex). ``None`` reads ``table.color``,
        then ``text.color``.
    header : bool or None, optional
        Whether the first row is a header. ``None`` reads ``table.header``.
    header_font : str or None, optional
        Font family of the header row. ``None`` reads ``table.header_font``,
        then takes ``font``.
    header_fontweight : str or int or None, optional
        Font weight of the header row. ``None`` reads
        ``table.header_fontweight``.
    header_case : str or None, optional
        ``"upper"`` or ``"lower"`` transforms the text of the header row (see
        :class:`~mate.elements.text.Text`). ``None`` reads
        ``table.header_case``; with none set the row is left as authored.
    header_color : str or None, optional
        Text color of the header row. ``None`` reads ``table.header_color``,
        then takes ``color``.
    header_bg_color : str or None, optional
        Fill behind the header row. ``None`` reads
        ``table.header_bg_color``; with none set the row has no fill.
    rules : str or None, optional
        The rules drawn: ``"horizontal"`` (above the table, under the header,
        below the table), ``"rows"`` (those and one between every two rows),
        ``"grid"`` (a frame and every cell boundary) or ``"none"``. ``None``
        reads ``table.rules``.
    rule_color : str or None, optional
        Color of the rules. ``None`` reads ``table.rule_color``, then takes
        ``color``.
    outer_rule_width : float or None, optional
        Width in cm of the rules around the table. ``None`` reads
        ``table.outer_rule_width``.
    inner_rule_width : float or None, optional
        Width in cm of the rules inside the table. ``None`` reads
        ``table.inner_rule_width``.
    padding_x, padding_y : float or None, optional
        Space in cm between a cell's text and the cell's left and right
        edges, and its top and bottom edges. ``None`` reads
        ``table.padding_x`` and ``table.padding_y``.
    bg_color : str or None, optional
        Fill behind the whole table. ``None`` reads ``table.bg_color``; with
        none set the table has no fill.
    stripe_color : str or None, optional
        Fill behind every second body row. ``None`` reads
        ``table.stripe_color``; with none set the rows have no fill.
    corner_radius : float or dict or None, optional
        Corner rounding of the fills and the frame in cm, as a radius for the
        four corners or a per-corner dict (see
        :class:`~mate.elements.shapes.Rectangle`). ``None`` reads
        ``table.corner_radius``.
    vertical_align : str or None, optional
        Where a cell shorter than its row sits: ``"top"``, ``"center"`` or
        ``"bottom"``. ``None`` reads ``table.vertical_align``.
    anchor, align, placement, z_order, id
        Keyword-only. See :class:`~mate.core.element.Element`.

    Attributes
    ----------
    cells : list[list[Text | None]]
        The cell texts row by row, the reveal markers left out; ``None`` for
        an empty cell.
    row_segments : list[int]
        The reveal segment of each row, indexing ``reveal_segments``.
    reveal_segments : list[list[Element]]
        Nodes grouped by reveal segment. A table with no reveal marker has
        one segment.
    column_align : list[HAlign]
        The alignment of each column.
    column_edges : list[float]
        The x of every column boundary in the table's local frame, from
        ``0`` at the left edge to the table's width.
    row_edges : list[float]
        The y of every row boundary in the table's local frame, from ``0``
        at the top edge down to minus the table's height.
    cell_tops : list[list[float]]
        The distance in cm from the top edge of each cell to the top of its
        text.
    widths, width, max_width, font, fontweight, fontsize, color, header, header_font, header_fontweight, header_case, header_color, header_bg_color, rules, rule_color, outer_rule_width, inner_rule_width, padding_x, padding_y, bg_color, stripe_color, corner_radius, vertical_align
        The resolved value of the parameter carrying the same name.
    """

    def __init__(
        self,
        rows: list | str,
        *,
        column_align: HAlign | list[HAlign | None] | None = None,
        widths: list[float] | None = None,
        width: float | None = None,
        max_width: float | None = None,
        font: str | None = None,
        fontweight: str | int | None = None,
        fontsize: float | None = None,
        color: str | None = None,
        header: bool | None = None,
        header_font: str | None = None,
        header_fontweight: str | int | None = None,
        header_case: str | None = None,
        header_color: str | None = None,
        header_bg_color: str | None = None,
        rules: Rules | None = None,
        rule_color: str | None = None,
        outer_rule_width: float | None = None,
        inner_rule_width: float | None = None,
        padding_x: float | None = None,
        padding_y: float | None = None,
        bg_color: str | None = None,
        stripe_color: str | None = None,
        corner_radius: float | dict[str, float] | None = None,
        vertical_align: VAlign | None = None,
        anchor: Anchor = "center",
        align: HAlign | None = None,
        placement: Placement = "fixed",
        z_order: float | None = None,
        id: IDKey | list[IDKey] | None = None,
    ) -> None:
        super().__init__(
            anchor=anchor,
            align=align,
            placement=placement,
            z_order=z_order,
            id=id,
        )
        self.widths = widths
        self.width = width
        self.max_width = max_width
        self.font = _option(font, "table.font", "text.font")
        self.fontweight = _option(fontweight, "table.fontweight", "text.fontweight")
        self.fontsize = _option(fontsize, "table.fontsize", "text.fontsize")
        self.color = _option(color, "table.color", "text.color")
        self.header = _option(header, "table.header")
        self.header_font = _option(header_font, "table.header_font") or self.font
        self.header_fontweight = _option(header_fontweight, "table.header_fontweight")
        self.header_case = _option(header_case, "table.header_case")
        self.header_color = _option(header_color, "table.header_color") or self.color
        self.header_bg_color = _option(header_bg_color, "table.header_bg_color")
        self.rules = _option(rules, "table.rules")
        self.rule_color = _option(rule_color, "table.rule_color") or self.color
        self.outer_rule_width = _option(outer_rule_width, "table.outer_rule_width")
        self.inner_rule_width = _option(inner_rule_width, "table.inner_rule_width")
        self.padding_x = _option(padding_x, "table.padding_x")
        self.padding_y = _option(padding_y, "table.padding_y")
        self.bg_color = _option(bg_color, "table.bg_color")
        self.stripe_color = _option(stripe_color, "table.stripe_color")
        self.corner_radius = _option(corner_radius, "table.corner_radius")
        self.vertical_align = _option(vertical_align, "table.vertical_align")
        if self.rules not in _RULES:
            raise ValueError(
                f"unknown table rules {self.rules!r}; valid: {', '.join(_RULES)}"
            )
        if self.vertical_align not in _VERTICAL_ALIGN_FRACTION:
            raise ValueError(
                f"unknown table vertical_align {self.vertical_align!r}; valid: "
                f"{', '.join(_VERTICAL_ALIGN_FRACTION)}"
            )

        delimiter_align = None
        if isinstance(rows, str):
            rows, delimiter_align = _scan_pipe_table(rows)
        self._read_rows(rows)
        self.column_align = self._resolve_column_align(column_align, delimiter_align)
        for row in self.cells:
            for cell, align in zip(row, self.column_align):
                if cell is not None:
                    cell.set_anchor(_CELL_ANCHOR[align][0])
                    cell.set_text_align(align)
        self._size()
        self._take_children(self.build())

    def _read_rows(self, rows: list) -> None:
        """Build the cell texts of ``rows`` and sort them into reveal segments.

        Leaves :attr:`cells`, :attr:`row_segments` and :attr:`reveal_segments`
        on the instance. A row whose cell count differs from the first row's
        raises :class:`ValueError`.
        """
        entries = [row for row in rows if row != _REVEAL]
        if not entries or not all(isinstance(row, (list, tuple)) for row in entries):
            raise ValueError(
                "a table takes a list of rows, each a list of cells, with "
                f"'||' entries as reveal markers; got {rows!r}"
            )
        columns = len(entries[0])
        if columns == 0:
            raise ValueError("a table row holds at least one cell")
        self.cells: list[list[Text | None]] = []
        self.row_segments: list[int] = []
        self.reveal_segments: list[list[Element]] = [[]]
        for row in rows:
            if row == _REVEAL:
                self.reveal_segments.append([])
                continue
            index = len(self.cells)
            if len(row) != columns:
                first = "header" if self.header else "first row"
                raise ValueError(
                    f"table row {index + 1} has {len(row)} cells, the {first} "
                    f"has {columns}: {list(row)!r}"
                )
            in_header = self.header and index == 0
            texts = [
                Text(
                    str(cell),
                    font=self.header_font if in_header else self.font,
                    fontsize=self.fontsize,
                    weight=self.header_fontweight if in_header else self.fontweight,
                    case=self.header_case if in_header else None,
                    fill_color=self.header_color if in_header else self.color,
                )
                if str(cell).strip()
                else None
                for cell in row
            ]
            self.cells.append(texts)
            self.row_segments.append(len(self.reveal_segments) - 1)
        # The part of a cell after a ``||`` of its own arrives that many
        # steps after the cell's row.
        for row, segment in zip(self.cells, self.row_segments):
            for cell in row:
                if cell is None:
                    continue
                self.reveal_segments[segment].append(cell)
                for offset, nodes in enumerate(cell.reveal_segments[1:], 1):
                    while len(self.reveal_segments) <= segment + offset:
                        self.reveal_segments.append([])
                    self.reveal_segments[segment + offset].extend(nodes)

    def _resolve_column_align(
        self,
        column_align: HAlign | list[HAlign | None] | None,
        delimiter_align: list[HAlign | None] | None,
    ) -> list[HAlign]:
        """Return the alignment of each column.

        A column takes its entry of a ``column_align`` list, else the one the
        delimiter row of a pipe table gives it, else a single ``column_align``
        value, else ``table.column_align``.
        """
        columns = len(self.cells[0])
        default = config.get("table.column_align")
        own: list[HAlign | None] = [None] * columns
        if isinstance(column_align, str):
            default = column_align
        elif column_align is not None:
            own = list(column_align)
            if len(own) != columns:
                raise ValueError(
                    f"table column_align has {len(own)} entries for {columns} "
                    f"columns: {own!r}"
                )
        resolved = [
            a or b or default
            for a, b in zip(own, delimiter_align or [None] * columns)
        ]
        unknown = [align for align in resolved if align not in _COLUMN_ALIGNS]
        if unknown:
            raise ValueError(
                f"unknown table column alignment {unknown[0]!r}; valid: "
                f"{', '.join(_COLUMN_ALIGNS)}"
            )
        return resolved

    def _column_widths(self, natural: list[float]) -> list[float]:
        """Return the width of each column, given their ``natural`` widths.

        ``widths`` shares the table's span out among the columns. Otherwise
        the columns keep their natural widths, grow by equal amounts up to
        ``width``, or give way from the widest down to ``width`` or
        ``max_width``.
        """
        total = sum(natural)
        if self.widths is not None:
            if len(self.widths) != len(natural) or min(self.widths) <= 0:
                raise ValueError(
                    f"table widths takes one positive number per column "
                    f"({len(natural)} columns), got {self.widths!r}"
                )
            span = self.width or self.max_width or total
            return [span * share / sum(self.widths) for share in self.widths]
        if self.width is not None and self.width >= total:
            grow = (self.width - total) / len(natural)
            return [width + grow for width in natural]
        limit = self.width if self.width is not None else self.max_width
        if limit is not None and limit < total:
            return _shrink_widest(natural, limit)
        return natural

    def _size(self) -> None:
        """Size the columns and the rows from the measured cells.

        Measures every cell in one pass. A cell wider than the room its
        column leaves it wraps at that room, and the wrapped cells are
        measured in a second pass. Leaves :attr:`column_edges`,
        :attr:`row_edges` and :attr:`cell_tops` on the instance.

        The box of a one-line text ends on its baseline, and its height is
        how far the line rises above it. Each row sets its cells that far
        apart at the top, which lines up their first baselines.
        """
        texts = [cell for row in self.cells for cell in row if cell is not None]
        measure_all(texts)
        columns = len(self.cells[0])
        padding = 2 * self.padding_x
        natural = [
            max((row[c].get_width() for row in self.cells if row[c] is not None), default=0.0)
            + padding
            for c in range(columns)
        ]
        # A cell holding a line break of its own gives no one-line height.
        rises = [
            [
                None if cell is None or "\n" in cell.get_text() else cell.get_height()
                for cell in row
            ]
            for row in self.cells
        ]
        column_widths = self._column_widths(natural)
        wrapped: list[Text] = []
        for row in self.cells:
            for cell, column_width in zip(row, column_widths):
                room = column_width - padding
                if cell is None or cell.get_width() <= room + _FIT_TOLERANCE:
                    continue
                if room <= 0:
                    raise ValueError(
                        f"a table of {columns} columns does not fit in "
                        f"{sum(column_widths):.2f} cm: a column {column_width:.2f} cm "
                        f"wide leaves no room inside its padding of "
                        f"{self.padding_x} cm a side"
                    )
                cell.set_max_width(room)
                wrapped.append(cell)
        if wrapped:
            measure_all(wrapped)

        self.column_edges: list[float] = [0.0]
        for column_width in column_widths:
            self.column_edges.append(self.column_edges[-1] + column_width)
        fraction = _VERTICAL_ALIGN_FRACTION[self.vertical_align]
        self.row_edges: list[float] = [0.0]
        self.cell_tops: list[list[float]] = []
        for row, row_rises in zip(self.cells, rises):
            rise = max((r for r in row_rises if r is not None), default=0.0)
            drops = [0.0 if r is None else rise - r for r in row_rises]
            heights = [
                0.0 if cell is None else drop + cell.get_height()
                for cell, drop in zip(row, drops)
            ]
            height = max(heights)
            self.cell_tops.append(
                [
                    self.padding_y + drop + fraction * (height - cell_height)
                    for drop, cell_height in zip(drops, heights)
                ]
            )
            self.row_edges.append(self.row_edges[-1] - height - 2 * self.padding_y)

    def build(self) -> list[Element]:
        """Return every element the table draws, positioned in its local frame.

        The fills come first, the rules over them and the cells on top. The
        origin is the table's top-left corner.
        """
        return [*self.build_fills(), *self.build_rules(), *self.build_cells()]

    def build_fills(self) -> list[Element]:
        """Return the fills: the table's, the header row's and the stripes.

        ``bg_color`` fills the whole table, ``header_bg_color`` the header
        row and ``stripe_color`` every second body row. A row's fill takes
        the ``corner_radius`` on the corners the row shares with the table
        and joins the row's reveal segment.
        """
        width = self.column_edges[-1]
        last = len(self.cells) - 1
        members: list[Element] = []
        if self.bg_color is not None:
            members.append(
                Rectangle(
                    width,
                    -self.row_edges[-1],
                    corner_radius=self.corner_radius,
                    fill_color=self.bg_color,
                    pos=(0.0, 0.0),
                    anchor="top-left",
                )
            )
        body_start = 1 if self.header else 0
        for index in range(len(self.cells)):
            if index < body_start:
                color = self.header_bg_color
            else:
                color = self.stripe_color if (index - body_start) % 2 else None
            if color is None:
                continue
            sides = (["top"] if index == 0 else []) + (["bottom"] if index == last else [])
            fill = Rectangle(
                width,
                self.row_edges[index] - self.row_edges[index + 1],
                corner_radius={
                    f"{side}-{end}": corner(self.corner_radius, f"{side}-{end}")
                    for side in sides
                    for end in ("left", "right")
                },
                fill_color=color,
                pos=(0.0, self.row_edges[index]),
                anchor="top-left",
            )
            members.append(fill)
            self.reveal_segments[self.row_segments[index]].append(fill)
        return members

    def build_rules(self) -> list[Element]:
        """Return the rules ``rules`` names.

        The rules around the table are ``outer_rule_width`` wide: a line
        above and one below, or with ``"grid"`` a frame rounded by
        ``corner_radius``. The ones inside are ``inner_rule_width`` wide. The
        rule under the header joins the header's reveal segment and any other
        rule between two rows the segment of the row below it; the rules
        between columns are cut where a reveal segment ends and each piece
        joins the segment of its rows. A width of zero builds no rule.
        """
        if self.rules == "none":
            return []
        width = self.column_edges[-1]
        bottom = self.row_edges[-1]
        outer = {"stroke_color": self.rule_color, "stroke_width": self.outer_rule_width}
        inner = {"stroke_color": self.rule_color, "stroke_width": self.inner_rule_width}
        members: list[Element] = []
        if self.inner_rule_width:
            for index in range(1, len(self.cells)):
                under_header = self.header and index == 1
                if self.rules == "horizontal" and not under_header:
                    continue
                y = self.row_edges[index]
                rule = Line((0.0, y), (width, y), **inner)
                members.append(rule)
                owner = index - 1 if under_header else index
                self.reveal_segments[self.row_segments[owner]].append(rule)
        if self.rules != "grid":
            if self.outer_rule_width:
                members.append(Line((0.0, 0.0), (width, 0.0), **outer))
                members.append(Line((0.0, bottom), (width, bottom), **outer))
            return members

        if self.inner_rule_width:
            start = 0
            for index in range(1, len(self.cells) + 1):
                segment = self.row_segments[start]
                if index < len(self.cells) and self.row_segments[index] == segment:
                    continue
                for x in self.column_edges[1:-1]:
                    rule = Line(
                        (x, self.row_edges[start]), (x, self.row_edges[index]), **inner
                    )
                    members.append(rule)
                    self.reveal_segments[segment].append(rule)
                start = index
        if self.outer_rule_width:
            members.append(
                Rectangle(
                    width,
                    -bottom,
                    corner_radius=self.corner_radius,
                    fill_opacity=0,
                    pos=(0.0, 0.0),
                    anchor="top-left",
                    **outer,
                )
            )
        return members

    def build_cells(self) -> list[Element]:
        """Return the cell texts, each placed in its cell.

        A cell sits ``padding_x`` inside the edge of its column its alignment
        names, or on the column's centre, and :attr:`cell_tops` below the top
        edge of its row.
        """
        members: list[Element] = []
        for index, row in enumerate(self.cells):
            for column, cell in enumerate(row):
                if cell is None:
                    continue
                left = self.column_edges[column] + self.padding_x
                right = self.column_edges[column + 1] - self.padding_x
                fraction = _CELL_ANCHOR[self.column_align[column]][1]
                cell.move_to(
                    (
                        left + fraction * (right - left),
                        self.row_edges[index] - self.cell_tops[index][column],
                    )
                )
                members.append(cell)
        return members

    def _copy(self, mapping: dict) -> Table:
        # Remap the `reveal_segments` and `cells` cross-references onto the
        # clones, like `Text._copy`.
        new = super()._copy(mapping)
        new.reveal_segments = [
            [mapping[id(node)] for node in seg] for seg in self.reveal_segments
        ]
        new.cells = [
            [None if cell is None else mapping[id(cell)] for cell in row]
            for row in self.cells
        ]
        return new
