"""Van Dyke template: A technical drawing on dark brown paper.

Every slide is a sheet of a technical drawing set: a deep brown ground ruled
with a fine grid, a hairline frame with zone marks in its margin, a boxed title
band, and a title block in the bottom-right corner carrying the project, the
author, the date, the scale and the slide number as the sheet number. All
content is drawn in one pale ink. The standard gray ramp runs from ``black``,
the ink, to ``white``, the ground.

Colours: re-tinted palette + ``vandyke.*`` (ground, grid_minor, grid_major,
ink, ink_muted, accent, table_header_ground).
Config: ``vandyke.label.font`` and ``vandyke.label.fontsize`` style the small
mono captions (title block labels, dimension labels, zone marks); the
``table.*`` keys draw tables with hairline cells.
Fonts: B612 for text and titles, B612 Mono for labels and subtitles.
Footer: the title block.
Directives: ``project`` and ``scale`` fill the title block of every later
sheet; ``section`` opens a numbered section sheet, and its number tags the
title band of every later slide.
Commands: ``> add dimension`` draws a dimension line; ``> add big number``
sets a figure in a dimensioned hairline box.
Fences: ``markdown contents`` turns a list into a drawing register, a ruled
table of numbered rows.
Defines: ``background``, ``on_slide_start``, ``add_cover``, ``add_title``,
``add_footer``, ``add_contents``, ``add_dimension``,
``add_big_number``.
"""

from __future__ import annotations

import functools
import math

from ..composition.layout import Region
from ..config import config
from ..core.directive import Directive
from ..core.drawable import Drawable
from ..core.element import Element, measure_all
from ..core.template import PresentationTemplateBase
from ..core.vec import Vec, VecLike
from ..elements.group import Group
from ..elements.shapes import Curve, Line, LineTo, MoveTo, Rectangle
from ..elements.table import Table
from ..elements.text import Text
from ..parser import BulletList, OrderedList, Paragraph, inlines_to_markdown

HAIRLINE = 0.018  # stroke width of every ruled line, in cm
_PT = 2.54 / 72  # one typographic point, in cm


@functools.cache
def _digit_size(font: str, fontsize: float) -> tuple[float, float]:
    """Return the measured width and height of a digit in ``font`` at
    ``fontsize``.
    """
    probe = Text("0", font=font, fontsize=fontsize, weight="regular")
    measure_all([probe])
    return probe.get_width(), probe.get_height()


def _polyline_segments(polylines) -> list:
    """Return the segments of one open :class:`Curve` drawing every polyline."""
    segments = []
    for points in polylines:
        segments.append(MoveTo(points[0]))
        segments += [LineTo(point) for point in points[1:]]
    return segments


def _strokes(polylines, color: str, width: float = HAIRLINE, **stroke) -> Curve:
    """Return one open :class:`Curve` stroking every polyline in ``color``."""
    return Curve(
        _polyline_segments(polylines),
        fill_opacity=0,
        stroke_color=color,
        stroke_width=width,
        **stroke,
    )


def _label(text: str, pos: VecLike, anchor: str, **text_kwargs) -> Text:
    """Return a caption in the ``vandyke.label`` role."""
    text_kwargs.setdefault("fill_color", "vandyke.ink_muted")
    return Text(
        text,
        font=config.get("vandyke.label.font"),
        fontsize=config.get("vandyke.label.fontsize"),
        weight="regular",
        letter_spacing=0.08,
        pos=pos,
        anchor=anchor,
        **text_kwargs,
    )


def _bullet_tick(size: float, color: str) -> Drawable:
    return Line(
        (-size / 2, -size / 2),
        (size / 2, size / 2),
        stroke_color=color,
        stroke_width=config.get("list.bullet.outline_width"),
    )


class DimensionLine(Group):
    """A drafting dimension between two points.

    The dimension line runs parallel to ``start -> end`` at ``offset``, past a
    slash tick at each end; extension lines lead back to the measured points,
    and the measurement is written over the middle of the line.

    Parameters
    ----------
    start, end : VecLike
        The measured points, in cm.
    label : str or None, optional
        The text over the line. ``None`` writes the distance in mm.
    offset : float, optional
        Distance in cm from the measured points to the dimension line, along
        the normal on the left of ``start -> end``; a negative value takes the
        right. ``0`` draws the line through the points, with no extension
        lines.
    color : str, optional
        Stroke and label colour (palette name or hex).
    """

    tick = 0.16  # length of an end tick, in cm
    overshoot = 0.12  # how far a line runs past the line it meets, in cm
    extension_gap = 0.08  # space between a measured point and its extension line

    def __init__(
        self,
        start: VecLike,
        end: VecLike,
        label: str | None = None,
        *,
        offset: float = 0.0,
        color: str = "vandyke.ink",
        **group_kwargs,
    ) -> None:
        start, end = Vec(*start), Vec(*end)
        length = float(math.hypot(*(end - start)))
        if length == 0:
            raise ValueError(
                f"a dimension needs two distinct points; got {tuple(start)} twice"
            )
        direction = (end - start) / length
        normal = Vec(-direction.y, direction.x)
        a, b = start + normal * offset, end + normal * offset

        polylines = [[a - direction * self.overshoot, b + direction * self.overshoot]]
        slash = (direction + normal) * (self.tick / 2 / math.sqrt(2))
        polylines += [[a - slash, a + slash], [b - slash, b + slash]]
        if offset != 0:
            side = math.copysign(1.0, offset)
            for point, foot in ((start, a), (end, b)):
                polylines.append(
                    [
                        point + normal * side * self.extension_gap,
                        foot + normal * side * self.overshoot,
                    ]
                )
        lines = _strokes(polylines, color)

        if label is None:
            label = f"{length * 10:.0f}"
        side = math.copysign(1.0, offset) if offset != 0 else 1.0
        if offset == 0 and normal.y < 0:
            side = -1.0
        font = config.get("vandyke.label.font")
        fontsize = config.get("vandyke.label.fontsize")
        lift = 0.07 + _digit_size(font, fontsize)[1] / 2
        text = _label(
            label,
            (a + b) / 2 + normal * side * lift,
            "center",
            fill_color=color,
        )
        angle = math.degrees(math.atan2(direction.y, direction.x))
        if angle > 90:
            angle -= 180
        elif angle <= -90:
            angle += 180
        if angle != 0:
            text.rotate(angle)

        super().__init__(children=[lines, text], **group_kwargs)


class PresentationTemplate(PresentationTemplateBase):
    sheet_margin = 0.45  # distance from the slide edge to the frame
    band_height = 1.4  # depth of the title band under the top of the frame
    tag_width = 1.2  # width of the section cell at the left of the title band
    grid_step = 0.5  # spacing of the minor grid lines
    grid_major_every = 5  # minor steps between two major grid lines
    title_block_columns = (4.0, 6.1, 7.8)  # cell edges from the block's left
    title_block_row = 0.46
    fonts = ["B612", "B612 Mono"]
    directive_properties = {
        "project": "the project named in the title block of every later sheet",
        "scale": "the scale written in the title block of every later sheet",
        "section": "open a numbered section sheet; its number tags every later title",
    }

    commands = {
        "add_dimension": "a dimension line between two points",
        "add_big_number": "a figure set large in a dimensioned hairline box",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#efe0c4",
                "darkest_gray": "#e2d0b1",
                "darker_gray": "#d1bb98",
                "dark_gray": "#b89e7c",
                "gray": "#8c705a",
                "lighter_gray": "#5e4232",
                "lightest_gray": "#4a3124",
                "white": "#3a2318",
                "red": "#f0937a",
                "orange": "#f2b16e",
                "yellow": "#ecd28a",
                "green": "#b9c98d",
                "aqua": "#9fcab8",
                "blue": "#a9bfd6",
                "purple": "#d4aac6",
                "vandyke.ground": "#3a2318",
                "vandyke.grid_minor": "#472d20",
                "vandyke.grid_major": "#5a3b2a",
                "vandyke.ink": "#efe0c4",
                "vandyke.ink_muted": "#b89e7c",
                "vandyke.accent": "#f2b16e",
                "vandyke.table_header_ground": "#301c13",
            }
        )

        config.set_multiple(
            {
                "vandyke.label.font": "B612 Mono",
                "vandyke.label.fontsize": 4.5,
                "text.font": "B612",
                "text.fontsize": 9.5,
                "text.color": "vandyke.ink",
                "text.line_gap": 0.16,
                "region.content.arrange_gap": 0.3,
                "title.font": "B612",
                "title.fontweight": "regular",
                "title.fontsize": 15.0,
                "title.color": "vandyke.ink",
                "subtitle.font": "B612 Mono",
                "subtitle.fontsize": 7.5,
                "subtitle.color": "vandyke.ink_muted",
                "h3.font": "B612",
                "h3.fontsize": 11.0,
                "h3.color": "vandyke.ink",
                "h4.font": "B612",
                "h4.fontsize": 10.0,
                "h4.color": "vandyke.ink",
                "h5.font": "B612",
                "h5.fontsize": 9.5,
                "h5.color": "vandyke.ink_muted",
                "h6.font": "B612",
                "h6.fontsize": 9.5,
                "h6.color": "vandyke.ink_muted",
                "cover.title.font": "B612",
                "cover.title.fontweight": "regular",
                "cover.title.fontsize": 24.0,
                "cover.title.color": "vandyke.ink",
                "cover.subtitle.font": "B612",
                "cover.subtitle.fontsize": 10.0,
                "cover.subtitle.color": "vandyke.ink",
                "math.color": "vandyke.ink",
                "list.bullet.symbols": ["tick", "dash", "square_outline"],
                "footer.font": "B612 Mono",
                "footer.fontsize": 5.5,
                "footer.color": "vandyke.ink",
                "table.fontsize": 8.5,
                "table.header_case": "upper",
                "table.header_bg_color": "vandyke.table_header_ground",
                "table.rules": "grid",
                "table.rule_color": "vandyke.ink",
                "table.outer_rule_width": 0.03,
                "table.inner_rule_width": HAIRLINE,
                "table.padding_x": 0.18,
                "table.padding_y": 0.13,
                "table.vertical_align": "center",
            }
        )
        self.bullet_symbols["tick"] = _bullet_tick

        self._sheet_fields = {"project": "", "drawn": "", "date": "", "scale": "NTS"}
        self._section_number = 0

    def setup_layout(self) -> None:
        m = self.sheet_margin
        H = config.slide_height
        frame_bottom = -H / 2 + m
        content_bottom = frame_bottom + 2 * self.title_block_row + 0.3
        content = self.layout.get("content")
        content.adjust_borders(
            left=-0.15,
            right=-0.15,
            top=-0.2,
            bottom=content.bottom.y - content_bottom,
        )

    # --- Directives ---------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Fill the title block fields and open a section sheet, then run the
        base directive handling.
        """
        if directive.get("cover"):
            title = directive.get("title")
            if title is not None and not self._sheet_fields["project"]:
                self._sheet_fields["project"] = str(title)
            for field, key in (("drawn", "author"), ("date", "date")):
                value = directive.get(key)
                if isinstance(value, (list, tuple)):
                    self._sheet_fields[field] = ", ".join(str(item) for item in value)
                elif value is not None:
                    self._sheet_fields[field] = str(value)
        for field in ("project", "scale"):
            value = directive.get(field)
            if value is not None:
                self._sheet_fields[field] = str(value)
        section = directive.get("section")
        if section is not None:
            self._section_number += 1
            self._open_section_sheet(str(section))
        super().on_directive(directive)

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return a copy of the sheet of the current kind of slide."""
        slide = self.current_slide
        if slide.is_cover:
            kind = "cover"
        elif slide.title is None and slide.subtitle is None:
            kind = "plain"
        elif self._section_number:
            kind = "tagged"
        else:
            kind = "titled"
        return self._sheet(kind).copy()

    @functools.cache
    def _sheet(self, kind: str) -> Group:
        """Return a drawing sheet: ground, grid, frame and zone marks, a
        graphic scale off the ``cover``, the title band on a ``titled`` sheet,
        and the band's section cell on a ``tagged`` one.
        """
        W, H = config.slide_width, config.slide_height
        m = self.sheet_margin
        group = Group(anchor="top-left")
        group.add(Rectangle(W, H, fill_color="vandyke.ground"))

        step = self.grid_step
        major = step * self.grid_major_every
        minor_lines, major_lines = [], []
        for half, axis in ((W / 2, "x"), (H / 2, "y")):
            for k in range(-int(half / step), int(half / step) + 1):
                c = k * step
                line = (
                    [(c, -H / 2), (c, H / 2)]
                    if axis == "x"
                    else [(-W / 2, c), (W / 2, c)]
                )
                (major_lines if k % self.grid_major_every == 0 else minor_lines).append(
                    line
                )
        group.add(_strokes(minor_lines, "vandyke.grid_minor", 0.012))
        group.add(_strokes(major_lines, "vandyke.grid_major", 0.016))

        left, right, top, bottom = -W / 2 + m, W / 2 - m, H / 2 - m, -H / 2 + m
        frame = [
            [(left, top), (right, top), (right, bottom), (left, bottom), (left, top)]
        ]

        # Zone marks: ticks at the zone boundaries in the margin, a number per
        # column and a letter per row at the zone centres.
        columns, rows = round(W / major / 2) * 2, round(H / major)
        ticks = []
        for i in range(1, columns):
            x = -W / 2 + i * W / columns
            ticks += [[(x, H / 2), (x, top)], [(x, -H / 2), (x, bottom)]]
        for j in range(1, rows):
            y = H / 2 - j * H / rows
            ticks += [[(-W / 2, y), (left, y)], [(W / 2, y), (right, y)]]
        group.add(_strokes(ticks, "vandyke.ink_muted", HAIRLINE))
        for i in range(columns):
            x = -W / 2 + (i + 0.5) * W / columns
            for y in (H / 2 - m / 2, -H / 2 + m / 2):
                group.add(_label(str(i + 1), (x, y), "center"))
        for j in range(rows):
            y = H / 2 - (j + 0.5) * H / rows
            for x in (-W / 2 + m / 2, W / 2 - m / 2):
                group.add(_label("ABCDEFGH"[j], (x, y), "center"))

        if kind in ("titled", "tagged"):
            band = top - self.band_height
            frame.append([(left, band), (right, band)])
            if kind == "tagged":
                cell = left + self.tag_width
                frame.append([(cell, band), (cell, top)])
        group.add(_strokes(frame, "vandyke.ink", 0.03))
        if kind != "cover":
            group.add(self._scale_bar(left + 0.35, bottom + 0.3))
        return group

    def _scale_bar(self, x: float, y: float) -> Group:
        """Return a graphic scale of 20 mm with its left end at ``(x, y)``."""
        segment, height = 0.5, 0.09
        pieces: list[Element] = []
        for i in range(4):
            pieces.append(
                Rectangle(
                    segment,
                    height,
                    pos=(x + i * segment, y),
                    anchor="bottom-left",
                    fill_color="vandyke.ink_muted",
                    fill_opacity=1 if i % 2 == 0 else 0,
                    stroke_color="vandyke.ink_muted",
                    stroke_width=HAIRLINE,
                )
            )
        for i, mark in enumerate(("0", "10", "20 MM")):
            pieces.append(
                _label(mark, (x + i * 2 * segment, y + height + 0.08), "bottom-left")
            )
        return Group(children=pieces)

    # --- Title block ----------------------------------------------------------
    def add_footer(self, show_total: bool = False) -> Group:
        """Build and return the title block, the slide number as its sheet."""
        number = self.current_slide.number
        if show_total and self.total_slides is None:
            raise ValueError(
                "add_footer(show_total=True) needs a declared total in the presentation"
            )
        sheet = f"{number:02d}"
        if show_total:
            sheet += f" / {self.total_slides:02d}"
        return self._title_block(sheet)

    def _title_block(self, sheet: str) -> Group:
        """Return the title block in the bottom-right corner of the frame."""
        W, H = config.slide_width, config.slide_height
        m, row = self.sheet_margin, self.title_block_row
        drawn_edge, scale_edge, width = self.title_block_columns
        right, bottom = W / 2 - m, -H / 2 + m
        left, top, middle = right - width, bottom + 2 * row, bottom + row

        rules = _strokes(
            [
                [(right, top), (left, top), (left, bottom)],
                [(left, middle), (right, middle)],
                [(left + scale_edge, top), (left + scale_edge, bottom)],
                [(left + drawn_edge, middle), (left + drawn_edge, bottom)],
            ],
            "vandyke.ink",
        )
        fields = self._sheet_fields
        cells = (
            ("PROJECT", fields["project"], left, top, scale_edge),
            ("SHEET", sheet, left + scale_edge, top, width - scale_edge),
            ("DRAWN", fields["drawn"], left, middle, drawn_edge),
            (
                "DATE",
                fields["date"],
                left + drawn_edge,
                middle,
                scale_edge - drawn_edge,
            ),
            ("SCALE", fields["scale"], left + scale_edge, middle, width - scale_edge),
        )
        pieces: list[Element] = [rules]
        pad, tracking = 0.07, 0.03
        font, fontsize = config.get("footer.font"), config.get("footer.fontsize")
        advance = _digit_size(font, fontsize)[0] + tracking * fontsize * _PT
        for caption, value, x, y, cell_width in cells:
            pieces.append(_label(caption, (x + pad, y - pad), "top-left"))
            # A value longer than its cell is cut to one line, ending in an ellipsis.
            fits = int((cell_width - 2 * pad + tracking * fontsize * _PT) / advance)
            value = value or "\u2014"
            if len(value) > fits:
                value = value[: fits - 1].rstrip() + "\u2026"
            pieces.append(
                Text(
                    value,
                    case="upper",
                    font=font,
                    fontsize=fontsize,
                    weight=config.get("footer.fontweight"),
                    fill_color=config.get("footer.color"),
                    letter_spacing=tracking,
                    pos=(x + pad, y - row + pad),
                    anchor="bottom-left",
                )
            )
        return Group(children=pieces)

    # --- Title ----------------------------------------------------------------
    def on_slide_start(self) -> None:
        """Fit the title region to the title band, right of the section cell
        once a section is running.
        """
        W, H = config.slide_width, config.slide_height
        m = self.sheet_margin
        left, top = -W / 2 + m, H / 2 - m
        text_left = left + (self.tag_width if self._section_number else 0) + 0.3
        text_right = W / 2 - m - 0.3
        title_region = self.layout.get("title")
        title_region.set_width(text_right - text_left)
        title_region.set_height(self.band_height - 0.4)
        title_region.set_center(
            ((text_left + text_right) / 2, top - self.band_height / 2)
        )
        title_region.set_arrange_gap(0.14)

    def add_title(self) -> Group:
        """Build the current slide's title in the title band: the title in
        capitals and the subtitle in mono under it, the running section number
        in the band's cell.
        """
        slide = self.current_slide
        W, H = config.slide_width, config.slide_height
        m = self.sheet_margin
        title_region = self.layout.get("title")

        members = Group()
        if self._section_number:
            members.add(
                Text(
                    f"{self._section_number:02d}",
                    font=config.get("vandyke.label.font"),
                    fontsize=14,
                    weight="regular",
                    fill_color="vandyke.accent",
                    pos=(
                        -W / 2 + m + self.tag_width / 2,
                        H / 2 - m - self.band_height / 2,
                    ),
                    anchor="center",
                )
            )

        if slide.title is not None:
            title_width = config.get("title.max_width")
            if title_width is None:
                title_width = title_region.width
            title = Text(
                slide.title,
                case="upper",
                font=config.get("title.font"),
                fontsize=config.get("title.fontsize"),
                weight=config.get("title.fontweight"),
                fill_color=config.get("title.color"),
                letter_spacing=0.08,
                max_width=title_width,
                line_gap=0.18,
            )
            title_region.add(title)
            members.add(title)

        if slide.subtitle is not None:
            subtitle_width = config.get("subtitle.max_width")
            if subtitle_width is None:
                subtitle_width = title_region.width
            subtitle = Text(
                slide.subtitle,
                case="upper",
                font=config.get("subtitle.font"),
                fontsize=config.get("subtitle.fontsize"),
                weight=config.get("subtitle.fontweight"),
                fill_color=config.get("subtitle.color"),
                letter_spacing=0.12,
                max_width=subtitle_width,
            )
            title_region.add(subtitle)
            members.add(subtitle)

        slide.add(members)
        return members

    # --- Cover and section sheets -------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the title boxed over a ruled subtitle cell, both
        dimensioned, an axonometric drawing to the right, and the title block.
        """
        W, H = config.slide_width, config.slide_height
        box_left, box_width, pad = -6.6, 7.6, 0.45

        subtitle = props.get("subtitle")
        if isinstance(subtitle, list):
            subtitle = "\\\n".join(subtitle)
        subtitle_el = None
        if subtitle:
            subtitle_el = Text(
                subtitle,
                font=config.get("cover.subtitle.font"),
                fontsize=config.get("cover.subtitle.fontsize"),
                weight=config.get("cover.subtitle.fontweight"),
                fill_color=config.get("cover.subtitle.color"),
                max_width=box_width - 2 * pad,
                anchor="center-left",
            )
        title_el = Text(
            title,
            case="upper",
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            letter_spacing=0.06,
            max_width=box_width - 2 * pad,
            line_gap=0.22,
            anchor="top-left",
        )
        self.fit_text_height([title_el], 4.2)
        measure_all([el for el in (title_el, subtitle_el) if el is not None])

        title_height = title_el.get_height() + 2 * pad
        cell_height = 0 if subtitle_el is None else subtitle_el.get_height() + 2 * 0.3
        total = title_height + cell_height
        box_top = 0.25 + total / 2
        title_el.move_to((box_left + pad, box_top - pad))
        rules = [
            [
                (box_left, box_top),
                (box_left + box_width, box_top),
                (box_left + box_width, box_top - total),
                (box_left, box_top - total),
                (box_left, box_top),
            ]
        ]
        elements: list[Element] = [
            title_el,
            _label("DRAWING TITLE", (box_left + 0.1, box_top - 0.1), "top-left"),
        ]
        if subtitle_el is not None:
            cell_top = box_top - title_height
            rules.append([(box_left, cell_top), (box_left + box_width, cell_top)])
            subtitle_el.move_to((box_left + pad, cell_top - cell_height / 2))
            elements.append(subtitle_el)
        elements.append(_strokes(rules, "vandyke.ink", 0.025))
        elements.append(
            DimensionLine(
                (box_left, box_top), (box_left + box_width, box_top), offset=0.45
            )
        )
        elements.append(
            DimensionLine((box_left, box_top - total), (box_left, box_top), offset=0.45)
        )
        elements.append(self._axonometric(4.25, -2.2))

        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices(
                (-W / 2 + 1.0, H / 2 - 1.0), (0.9, -H / 2 + 0.75)
            )
            elements += self.cover_logos(logos, frame)

        members = Group(children=elements)
        self.current_slide.add(members)
        self.current_slide.add(self._title_block("00"))
        return members

    def _axonometric(self, cx: float, cy: float) -> Group:
        """Return an isometric drawing of a six-storey block with a setback
        top floor, its near ground corner at ``(cx, cy)``: storey lines and
        bays on the two near faces, hidden edges dashed, drafting overshoots at
        the corners, and three dimensions.
        """
        scale = 0.95
        cos30 = math.cos(math.pi / 6)
        length, depth, height, storeys = 3.6, 2.6, 2.4, 6

        def p(x: float, y: float, z: float) -> Vec:
            return Vec(cx + (x - y) * cos30 * scale, cy + ((x + y) / 2 + z) * scale)

        a, b, h = length, depth, height
        outline = [
            [p(a, 0, 0), p(0, 0, 0), p(0, b, 0)],
            [p(0, 0, 0), p(0, 0, h)],
            [p(a, 0, 0), p(a, 0, h)],
            [p(0, b, 0), p(0, b, h)],
            [p(0, 0, h), p(a, 0, h), p(a, b, h), p(0, b, h), p(0, 0, h)],
        ]
        x0, x1, y0, y1, top = 0.7, 2.5, 0.6, 1.9, h + 0.55
        outline += [
            [p(x1, y0, h), p(x1, y0, top), p(x0, y0, top), p(x0, y0, h)],
            [p(x0, y0, top), p(x0, y1, top), p(x0, y1, h)],
            [p(x1, y0, top), p(x1, y1, top), p(x0, y1, top)],
        ]
        detail = []
        for k in range(1, storeys):
            z = k * h / storeys
            detail.append([p(a, 0, z), p(0, 0, z), p(0, b, z)])
        for x in (a / 3, 2 * a / 3):
            detail.append([p(x, 0, 0), p(x, 0, h)])
        detail.append([p(0, b / 2, 0), p(0, b / 2, h)])
        hidden = [[p(a, 0, 0), p(a, b, 0), p(0, b, 0)], [p(a, b, 0), p(a, b, h)]]

        construction = []
        reach = 0.28
        for start, end in (
            ((0, 0, 0), (a, 0, 0)),
            ((0, 0, 0), (0, b, 0)),
            ((0, 0, 0), (0, 0, h)),
            ((a, 0, h), (0, 0, h)),
            ((0, b, h), (0, 0, h)),
            ((a, 0, 0), (a, 0, h)),
            ((0, b, 0), (0, b, h)),
            ((a, b, h), (a, 0, h)),
            ((a, b, h), (0, b, h)),
        ):
            s, e = p(*start), p(*end)
            u = (e - s) / float(math.hypot(*(e - s)))
            construction += [[s - u * reach, s], [e, e + u * reach]]

        pieces: list[Element] = [
            _strokes(construction, "vandyke.ink_muted", 0.012),
            _strokes(hidden, "vandyke.ink_muted", 0.014, stroke_dash="dashed"),
            _strokes(detail, "vandyke.ink_muted", 0.014),
            _strokes(outline, "vandyke.ink", 0.022),
            DimensionLine(p(0, 0, 0), p(a, 0, 0), label=f"{a * 1000:.0f}", offset=-0.4),
            DimensionLine(p(0, 0, 0), p(0, b, 0), label=f"{b * 1000:.0f}", offset=0.4),
            DimensionLine(p(0, b, 0), p(0, b, h), label=f"{h * 1000:.0f}", offset=0.4),
        ]
        return Group(children=pieces)

    def _open_section_sheet(self, name: str) -> None:
        """Build an uncounted section sheet: the section number in a square
        cell beside the section name, both dimensioned.
        """
        self.new_slide(counted=False)
        cell, box_width, height = 3.0, 8.4, 3.0
        left = -(cell + box_width) / 2 - 0.4
        top = height / 2 + 0.2
        right = left + cell + box_width
        bottom = top - height
        rules = _strokes(
            [
                [
                    (left, top),
                    (right, top),
                    (right, bottom),
                    (left, bottom),
                    (left, top),
                ],
                [(left + cell, top), (left + cell, bottom)],
            ],
            "vandyke.ink",
            0.025,
        )
        number = Text(
            f"{self._section_number:02d}",
            font=config.get("vandyke.label.font"),
            fontsize=58,
            weight="regular",
            fill_color="vandyke.accent",
            pos=(left + cell / 2, (top + bottom) / 2),
            anchor="center",
        )
        caption = _label("SECTION", (left + cell + 0.4, top - 0.35), "top-left")
        title = Text(
            name,
            case="upper",
            font=config.get("cover.title.font"),
            fontsize=20,
            weight=config.get("cover.title.fontweight"),
            fill_color="vandyke.ink",
            letter_spacing=0.06,
            line_gap=0.2,
            max_width=box_width - 0.8,
            pos=(left + cell + 0.4, (top + bottom) / 2 - 0.15),
            anchor="center-left",
        )
        self.fit_text_height([title], height - 1.1)
        dimensions = [
            DimensionLine((left, top), (right, top), offset=0.45),
            DimensionLine((left, bottom), (left + cell, bottom), offset=-0.45),
            DimensionLine((right, bottom), (right, top), offset=-0.45),
        ]
        self.current_slide.add(
            Group(children=[rules, number, caption, title, *dimensions])
        )
        self.current_slide.add(self._title_block(f"S{self._section_number:02d}"))
        self.end_slide()

    # --- Commands -------------------------------------------------------------
    def add_dimension(
        self,
        start: VecLike,
        end: VecLike,
        label: str | None = None,
        *,
        offset: float = 0.0,
        color: str = "vandyke.ink",
    ) -> DimensionLine:
        """Draw a :class:`DimensionLine` from ``start`` to ``end``, floating at
        its own coordinates. ``label`` defaults to the distance in mm.
        """
        el = DimensionLine(start, end, label, offset=offset, color=color)
        self.current_slide.add(el)
        return el

    def add_contents(self, blocks: list, args: str) -> Table:
        """Render a ``markdown contents`` body as a drawing register: a table
        with hairline cells of numbered rows.

        The body is one list; each item's first paragraph is a title, and a
        second paragraph, after a blank line, its description. An ordered
        list numbers from its own start. ``args`` takes the options of a
        ``markdown table`` fence.
        """
        if len(blocks) != 1 or not isinstance(blocks[0], (BulletList, OrderedList)):
            raise ValueError(
                "a 'markdown contents' body is one list, each item a title with "
                "an optional description paragraph after a blank line"
            )
        start = blocks[0].start if isinstance(blocks[0], OrderedList) else 1
        number_font = config.get("vandyke.label.font")
        rows = [["No.", "Title", "Description"]]
        for number, item in enumerate(blocks[0].items, start=start):
            paragraphs = [b for b in item.blocks if isinstance(b, Paragraph)]
            if (
                not paragraphs
                or len(paragraphs) != len(item.blocks)
                or len(paragraphs) > 2
            ):
                raise ValueError(
                    f"'markdown contents' item {number}: an item is a title "
                    "paragraph and at most one description paragraph"
                )
            title = inlines_to_markdown(paragraphs[0].inlines)
            description = ""
            if len(paragraphs) == 2:
                description = inlines_to_markdown(paragraphs[1].inlines)
                description += ' [[color="vandyke.ink_muted"]]'
            rows.append(
                [
                    f'[{number:02d}][font="{number_font}", fontsize=13, '
                    'color="vandyke.accent", weight="regular"]',
                    f'{title} [[case="upper", letter_spacing=0.06]]',
                    description,
                ]
            )
        return self.add_table(
            rows,
            options=args,
            widths=[0.5, 1.45, 3.6],
            column_align=["right", None, None],
            padding_y=0.2,
        )

    def add_big_number(
        self,
        value: str,
        caption: str | None = None,
        unit: str | None = None,
        region: str = "active",
    ) -> Group:
        """Add a figure set large in a hairline box, its ``caption`` in a ruled
        cell under it, the box dimensioned above and on its right.

        ``unit`` follows the figure, smaller and in the accent colour.
        """
        target_region = self.resolve_region(region)
        width = min(target_region.width - self.content_indent - 0.6, 10.0)
        figure_height, pad = 2.6, 0.45

        source = str(value)
        if unit:
            source += f'\u2009[{unit}][fontsize=22, color="vandyke.accent"]'
        pieces: list[Element] = [
            Text(
                source,
                font=config.get("title.font"),
                fontsize=54,
                fill_color="vandyke.ink",
                pos=(pad, -figure_height / 2),
                anchor="center-left",
            )
        ]
        height = figure_height
        polylines = []
        if caption:
            caption_el = Text(
                caption,
                fill_color="vandyke.ink",
                max_width=width - 2 * pad,
                line_gap=0.14,
                anchor="center-left",
            )
            caption_height = caption_el.get_height() + 0.6
            caption_el.move_to((pad, -figure_height - caption_height / 2))
            pieces.append(caption_el)
            polylines.append([(0, -figure_height), (width, -figure_height)])
            height += caption_height
        polylines.append([(0, 0), (width, 0), (width, -height), (0, -height), (0, 0)])
        pieces.append(_strokes(polylines, "vandyke.ink", 0.025))
        pieces.append(DimensionLine((0, 0), (width, 0), offset=0.4))
        pieces.append(DimensionLine((width, -height), (width, 0), offset=-0.4))
        return self._stack(Group(children=pieces), target_region)

    def _stack(self, members: Group, target_region: Region) -> Group:
        """Add ``members`` to the slide and stack it in ``target_region``."""
        members.indent = self.content_indent
        self.current_slide.add(members)
        target_region.add(members)
        return members
