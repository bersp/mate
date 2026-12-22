"""Cutout template: Orange frame, thick outlines and stickers.

Neo-brutalist: a grey paper panel inside a coloured frame, flat geometric
stickers (half discs, quarter rings, rounded squares, tabs) with a thick dark
outline and a hard offset shadow pinned over the panel's corners, condensed
caps for titles, and a cover in one flat colour whose title is set as stacked,
slightly rotated bands. Cards, pills, code blocks, tables and images carry the
same ink outline and hard shadow.
Colours: full palette + ``cutout.*`` (paper, frame, cover, cover_grid, ink,
card, lime, blue, mint).
Config: ``cutout.frame_width`` is the width of the coloured frame,
``cutout.outline_width`` and ``cutout.shadow_offset`` the ink outline and the
hard shadow of every outlined piece, ``cutout.image_corner_radius`` the corner
radius of an image, and ``cutout.accents`` the fills stat boxes cycle through.
Directives: ``section`` opens a numbered, uncounted section slide (a
``subtitle`` on the same directive goes under its title) and prints the
section in a tab on the panel's top edge of every later slide.
Fonts: League Gothic for titles, Albert Sans for the text, Martian Mono for
code.
Footer: the page number in an outlined box on the panel's bottom edge.
Defines: ``background``, ``on_slide_start``, ``on_slide_arranged``,
``add_cover``, ``add_title``, ``add_footer``, ``add_code``, ``add_table``,
``add_image``, the commands ``card``, ``pill`` and ``statement``, and the
fences ``markdown steps`` and ``markdown stats``.
"""

from __future__ import annotations

import functools
import math
from itertools import cycle

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.authoring import eval_props
from ..core.directive import Directive
from ..core.drawable import Drawable
from ..core.element import Element, anchor_offsets, measure_all
from ..core.template import PresentationTemplateBase, check_placement_options
from ..elements.code import Code, corner
from ..elements.group import Group
from ..elements.image import Image
from ..elements.shapes import Circle, Close, CubicTo, Curve, Line, LineTo, MoveTo
from ..elements.shapes import Polygon, Rectangle
from ..elements.spacing import VSpace
from ..elements.table import Table
from ..elements.text import Text
from ..parser import BulletList, Paragraph, inlines_to_markdown

_PT_TO_CM = 2.54 / 72


def _arc(center, radius, start, end):
    """Return the ``CubicTo`` segments tracing an arc of ``radius`` about
    ``center`` from angle ``start`` to ``end`` (degrees, counterclockwise).
    """
    pieces = max(1, math.ceil(abs(end - start) / 90))
    step = math.radians(end - start) / pieces
    k = 4 / 3 * math.tan(step / 4)
    cx, cy = center
    segments = []
    a = math.radians(start)
    for _ in range(pieces):
        b = a + step
        p0 = (cx + radius * math.cos(a), cy + radius * math.sin(a))
        p3 = (cx + radius * math.cos(b), cy + radius * math.sin(b))
        c1 = (p0[0] - k * radius * math.sin(a), p0[1] + k * radius * math.cos(a))
        c2 = (p3[0] + k * radius * math.sin(b), p3[1] - k * radius * math.cos(b))
        segments.append(CubicTo(c1, c2, p3))
        a = b
    return segments


def _polar(center, radius, angle):
    """Return the point at ``radius`` from ``center`` along ``angle`` degrees."""
    a = math.radians(angle)
    return (center[0] + radius * math.cos(a), center[1] + radius * math.sin(a))


def _half_disc(center, radius, angle, fill_color):
    """Return a half disc whose dome spans ``angle`` to ``angle + 180``."""
    segments = [MoveTo(_polar(center, radius, angle))]
    segments += _arc(center, radius, angle, angle + 180)
    segments.append(Close())
    return Curve(segments, fill_color=fill_color)


def _quarter_ring(center, outer, inner, angle, fill_color):
    """Return a quarter ring spanning ``angle`` to ``angle + 90``."""
    segments = [MoveTo(_polar(center, outer, angle))]
    segments += _arc(center, outer, angle, angle + 90)
    segments.append(LineTo(_polar(center, inner, angle + 90)))
    segments += _arc(center, inner, angle + 90, angle)
    segments.append(Close())
    return Curve(segments, fill_color=fill_color)


def _with_hard_shadow(shape: Drawable) -> list[Drawable]:
    """Outline ``shape`` in ink and return it after its hard shadow.

    The shadow is a copy filled in ink, offset by ``cutout.shadow_offset``
    to the right and down.
    """
    offset = config.get("cutout.shadow_offset")
    shape.set_stroke_color("cutout.ink")
    shape.set_stroke_width(config.get("cutout.outline_width"))
    shadow = shape.copy()
    shadow.set_fill_color("cutout.ink")
    shadow.shift((offset, -offset))
    return [shadow, shape]


@functools.cache
def _cap_height(font: str, fontsize: float, weight: str | int) -> float:
    """Return the measured height of a capital in ``font`` at ``fontsize``."""
    probe = Text("H", font=font, fontsize=fontsize, weight=weight)
    measure_all([probe])
    return probe.get_height()


def _bullet_outlined_square(size: float, color: str) -> Drawable:
    return Rectangle(
        size,
        size,
        fill_color="cutout.frame",
        stroke_color=color,
        stroke_width=config.get("list.bullet.outline_width"),
    )


def _panel_edges() -> tuple[float, float, float, float]:
    """Return the left, right, top and bottom edges of the paper panel."""
    W, H = config.slide_width, config.slide_height
    frame = config.get("cutout.frame_width")
    return -W / 2 + frame, W / 2 - frame, H / 2 - frame, -H / 2 + frame


def _pill_pieces(
    left: float,
    top: float,
    width: float,
    height: float,
    fill_color: str,
    tail: str | None,
) -> list[Drawable]:
    """Return the shadow, the pointer and the fully rounded box of a pill.

    The box spans ``width`` by ``height`` from its top-left corner; ``tail``
    names the side carrying a speech-bubble pointer, or is ``None``. A
    smaller triangle over the pointer hides the box's outline where the two
    meet.
    """
    outline = config.get("cutout.outline_width")
    box = Rectangle(
        width,
        height,
        corner_radius=min(height / 2, 0.32),
        fill_color=fill_color,
        pos=(left, top),
        anchor="top-left",
    )
    if tail is None:
        return _with_hard_shadow(box)
    base, length = 0.46, 0.32
    sides = {
        "bottom": ((left + width / 2, top - height), (1, 0), (0, -1)),
        "top": ((left + width / 2, top), (1, 0), (0, 1)),
        "left": ((left, top - height / 2), (0, 1), (-1, 0)),
        "right": ((left + width, top - height / 2), (0, 1), (1, 0)),
    }
    (mx, my), (ax, ay), (nx, ny) = sides[tail]

    def point(along, out):
        return (mx + along * ax + out * nx, my + along * ay + out * ny)

    pointer = Polygon(
        [point(-base / 2, -outline), point(base / 2, -outline), point(0, length)],
        fill_color=fill_color,
    )
    inset = base / 2 - 1.3 * outline
    cover = Polygon(
        [
            point(-inset, -1.5 * outline),
            point(inset, -1.5 * outline),
            point(0, length - 2.2 * outline),
        ],
        fill_color=fill_color,
    )
    pointer_shadow, pointer = _with_hard_shadow(pointer)
    box_shadow, box = _with_hard_shadow(box)
    return [pointer_shadow, box_shadow, pointer, box, cover]


class Pill(Group):
    """A bold label in a fully rounded box with an ink outline and a hard shadow.

    The group holds the label; :meth:`add_frame` draws the box around the
    label's measured box once it is placed. With no ``pos`` the label sits
    in a local frame whose origin is the box's top-left corner.

    Parameters
    ----------
    text : str
        The label, Markdown inline markup allowed.
    fill_color : str, optional
        Box fill (palette name or hex). ``"cutout.card"`` by default.
    text_color : str or None, optional
        Label color. ``None`` reads ``text.color``.
    fontsize : float or None, optional
        Label size in points. ``None`` is 0.85 of ``text.fontsize``.
    tail : str or None, optional
        Side carrying a speech-bubble pointer: ``"top"``, ``"bottom"``,
        ``"left"`` or ``"right"``. ``None`` draws none.
    max_width : float or None, optional
        Width in cm the label wraps at.
    pos : tuple or None, optional
        Point the box's ``anchor`` sits at.
    anchor : str, optional
        Point of the box placed at ``pos``. ``"center"`` by default.
    z_order, id
        See :class:`~mate.elements.group.Group`.
    """

    tails = ("top", "bottom", "left", "right")
    padding_x = 0.32
    padding_y = 0.17

    def __init__(
        self,
        text: str,
        *,
        fill_color: str = "cutout.card",
        text_color: str | None = None,
        fontsize: float | None = None,
        tail: str | None = None,
        max_width: float | None = None,
        pos: tuple[float, float] | None = None,
        anchor: str = "center",
        **group_kwargs,
    ) -> None:
        if tail is not None and tail not in self.tails:
            raise ValueError(
                f"pill tail {tail!r} is not a side; use one of "
                f"{', '.join(map(repr, self.tails))} or None."
            )
        self.box_color = fill_color
        self.tail = tail
        self.floating = pos is not None
        if pos is None:
            label_pos, label_anchor = (self.padding_x, -self.padding_y), "top-left"
        else:
            h_mul, v_mul = anchor_offsets(anchor)
            label_pos = (
                pos[0] + (1 - 2 * h_mul) * self.padding_x,
                pos[1] - (2 * v_mul - 1) * self.padding_y,
            )
            label_anchor = anchor
        self.label = Text(
            text,
            font=config.get("text.font"),
            fontsize=0.85 * config.get("text.fontsize")
            if fontsize is None
            else fontsize,
            weight="bold",
            fill_color=config.get("text.color") if text_color is None else text_color,
            max_width=max_width,
            pos=label_pos,
            anchor=label_anchor,
        )
        super().__init__([self.label], **group_kwargs)

    def box_height_estimate(self) -> float:
        """Return the height of the box around a one-line label."""
        return (
            _cap_height(self.label.font, self.label.fontsize, "bold")
            + 2 * self.padding_y
        )

    def add_frame(self) -> None:
        """Add the shadow, the pointer and the box around the measured label,
        drawn half a step under the label.
        """
        z_order = self.get_effective_z_order() - 0.5
        x, y, w, h = self.label.get_bbox()
        self.box_width = w + 2 * self.padding_x
        self.box_height = h + 2 * self.padding_y
        pieces = _pill_pieces(
            x - w / 2 - self.padding_x,
            y + h / 2 + self.padding_y,
            self.box_width,
            self.box_height,
            self.box_color,
            self.tail,
        )
        for piece in pieces:
            piece.set_z_order(z_order)
            self.add(piece)


class Card(Group):
    """A white card with an ink outline and a hard shadow, holding a paragraph.

    A ``title`` sits in a :class:`Pill` pinned on the card's top edge, its type
    shrunk when the pill is wider than the card. The
    group holds the texts, laid out in a local frame whose origin is the
    top-left corner of the whole element; :meth:`add_frame` draws the card
    around the measured body once the card is placed.

    Parameters
    ----------
    text : str
        The body, Markdown inline markup allowed.
    width : float
        Width in cm, shadow included.
    height : float or None, optional
        Height in cm, shadow and title included; ``None`` fits the body. A
        height below what the body needs is raised to it.
    title : str or None, optional
        Label of the pill on the top edge.
    fill_color, title_fill_color : str, optional
        Card and pill fills (palette names or hex).
    anchor, align, z_order, id
        See :class:`~mate.elements.group.Group`.
    """

    padding = 0.38
    pill_inset = 0.2  # least distance from the title pill to the card's sides

    def __init__(
        self,
        text: str,
        *,
        width: float,
        height: float | None = None,
        title: str | None = None,
        fill_color: str = "cutout.card",
        title_fill_color: str = "cutout.lime",
        **group_kwargs,
    ) -> None:
        self.width = width
        self.height = height
        self.box_color = fill_color
        offset = config.get("cutout.shadow_offset")
        box_width = width - offset
        members: list[Element] = []
        self.title_pill = None
        if title is None:
            self.card_top, text_top = 0.0, -self.padding
        else:
            self.title_pill = Pill(
                title,
                fill_color=title_fill_color,
                pos=(self.pill_inset, 0.0),
                anchor="top-left",
            )
            label = self.title_pill.label
            room = box_width - 2 * (self.pill_inset + Pill.padding_x)
            if label.get_width() > room:
                label.set_fontsize(label.fontsize * room / label.get_width())
            pill_height = self.title_pill.box_height_estimate()
            self.card_top, text_top = -pill_height / 2, -pill_height - 0.36
            members.append(self.title_pill)
        self.placeholder = Rectangle(
            box_width,
            0.01 if height is None else height,
            fill_opacity=0,
            pos=(0.0, 0.0),
            anchor="top-left",
        )
        members.append(self.placeholder)
        self.body = Text(
            text,
            font=config.get("text.font"),
            fontsize=config.get("text.fontsize"),
            max_width=box_width - 2 * self.padding,
            pos=(self.padding, text_top),
            anchor="top-left",
        )
        members.append(self.body)
        super().__init__(members, **group_kwargs)

    def add_frame(self) -> None:
        """Add the shadow and the card around the measured body, and the box
        of the title pill.
        """
        offset = config.get("cutout.shadow_offset")
        outline = config.get("cutout.outline_width")
        left, group_top = self.placeholder.pos
        top = group_top + self.card_top
        bottom = self.body.get_bbox()[1] - self.body.get_bbox()[3] / 2 - self.padding
        if self.height is not None:
            bottom = min(bottom, group_top - self.height + offset + outline)
        card = Rectangle(
            self.width - offset,
            top - bottom,
            corner_radius=0.16,
            fill_color=self.box_color,
            pos=(left, top),
            anchor="top-left",
        )
        if self.title_pill is not None:
            self.title_pill.add_frame()
        for piece in _with_hard_shadow(card):
            piece.set_z_order(self.get_effective_z_order() - 1)
            self.add(piece)


class FramedImage(Group):
    """An image with rounded corners, an ink outline and a hard shadow.

    The group holds the image; :meth:`add_frame` draws the outline and the
    shadow around its measured box once it is placed.

    Parameters
    ----------
    image : Image
        The picture.
    align, z_order, id
        See :class:`~mate.elements.group.Group`.
    """

    def __init__(self, image: Image, **group_kwargs) -> None:
        self.image = image
        super().__init__([image], **group_kwargs)

    def add_frame(self) -> None:
        """Add the shadow under the image and the outline over its edge."""
        x, y, w, h = self.image.get_bbox()
        radius = self.image.get_corner_radius()
        outline = Rectangle(
            w,
            h,
            corner_radius=radius,
            fill_opacity=0,
            pos=(x, y),
        )
        shadow, outline = _with_hard_shadow(outline)
        shadow.set_fill_opacity(1)
        shadow.set_z_order(-1)
        outline.set_z_order(0.5)
        self.add(shadow)
        self.add(outline)


class StatBox(Group):
    """A big number in a flat coloured box with an ink outline and a hard
    shadow, with a note under the box.

    Built in a local frame whose origin is the box's top-left corner.

    Parameters
    ----------
    number : str
        The figure, set in condensed caps.
    note : str or None
        The line under the box, Markdown inline markup allowed.
    width : float
        Width in cm, shadow included.
    fill_color : str
        Box fill (palette name or hex).
    anchor, z_order, id
        See :class:`~mate.elements.group.Group`.
    """

    def __init__(
        self,
        number: str,
        note: str | None,
        *,
        width: float,
        fill_color: str,
        **group_kwargs,
    ) -> None:
        self.number = number
        self.note = note
        self.width = width
        self.box_color = fill_color
        self.fontsize = 2.6 * config.get("text.fontsize")
        super().__init__(self.build(), **group_kwargs)

    def build(self) -> list[Element]:
        """Return the shadow, the box, the number and the note."""
        offset = config.get("cutout.shadow_offset")
        pad = 0.3
        box_width = self.width - offset
        box_height = self.fontsize * _PT_TO_CM * 1.25
        box = Rectangle(
            box_width,
            box_height,
            fill_color=self.box_color,
            pos=(0.0, 0.0),
            anchor="top-left",
        )
        members: list[Element] = _with_hard_shadow(box)
        members.append(
            Text(
                self.number,
                font=config.get("title.font"),
                fontsize=self.fontsize,
                weight=config.get("title.fontweight"),
                case="upper",
                fill_color="cutout.ink",
                pos=(pad, -box_height / 2),
                anchor="center-left",
            )
        )
        if self.note is not None:
            members.append(
                Text(
                    self.note,
                    font=config.get("text.font"),
                    fontsize=0.9 * config.get("text.fontsize"),
                    max_width=box_width - 0.1,
                    pos=(0.05, -box_height - offset - 0.3),
                    anchor="top-left",
                )
            )
        return members


class StepRow(Group):
    """A row of numbered steps: outlined number boxes joined by a rule, a
    label in condensed caps under each box and a note under the label.

    Built in a local frame whose origin is the row's top-left corner.

    Parameters
    ----------
    steps : list of (str, str or None)
        The label and the note of each step.
    width : float
        Width in cm the columns share.
    anchor, z_order, id
        See :class:`~mate.elements.group.Group`.
    """

    def __init__(
        self,
        steps: list[tuple[str, str | None]],
        *,
        width: float,
        **group_kwargs,
    ) -> None:
        self.steps = steps
        self.width = width
        self.column_width = width / len(steps)
        super().__init__(self.build(), **group_kwargs)

    def build(self) -> list[Element]:
        """Return the rule, the number boxes, the labels and the notes."""
        fontsize = config.get("text.fontsize")
        label_font = config.get("title.font")
        label_size = 1.75 * fontsize
        label_weight = config.get("title.fontweight")
        label_height = _cap_height(label_font, label_size, label_weight)
        box_width, box_height = 1.3, 0.85
        centers = [(i + 0.5) * self.column_width for i in range(len(self.steps))]
        members: list[Element] = []
        if len(centers) > 1:
            members.append(
                Line(
                    (centers[0], -box_height / 2),
                    (centers[-1], -box_height / 2),
                    stroke_color="cutout.ink",
                    stroke_width=config.get("cutout.outline_width"),
                )
            )
        label_top = -box_height - 0.5
        for index, (x, (label, note)) in enumerate(zip(centers, self.steps)):
            box = Rectangle(
                box_width,
                box_height,
                fill_color="cutout.lime",
                pos=(x, -box_height / 2),
            )
            members += _with_hard_shadow(box)
            members.append(
                Text(
                    f"{index + 1:02d}",
                    font=label_font,
                    fontsize=2.0 * fontsize,
                    weight=label_weight,
                    fill_color="cutout.ink",
                    pos=(x, -box_height / 2),
                )
            )
            members.append(
                Text(
                    label,
                    font=label_font,
                    fontsize=label_size,
                    weight=label_weight,
                    case="upper",
                    pos=(x, label_top),
                    anchor="top-center",
                )
            )
            if note is not None:
                members.append(
                    Text(
                        note,
                        font=config.get("text.font"),
                        fontsize=0.9 * fontsize,
                        max_width=self.column_width - 0.5,
                        text_align="center",
                        pos=(x, label_top - label_height - 0.25),
                        anchor="top-center",
                    )
                )
        return members


class CutoutCode(Code):
    """A :class:`Code` drawn as a card: an ink outline, a hard shadow, and an
    ink header bar carrying the ``title``.

    The ``width`` includes the shadow. Parameters as
    :class:`~mate.elements.code.Code`.
    """

    def build(self) -> list[Element]:
        offset = config.get("cutout.shadow_offset")
        gutter = 0.0
        if self.numbers:
            digits = len(str(self.numbers_start + len(self.lines) - 1))
            gutter = digits * self.char_width + 1.5 * self.char_width
        code_x = self.padding + gutter
        header_height = 0.0 if self.title is None else self.line_step + self.padding
        if self.width is None:
            width = code_x + self.max_columns * self.char_width + self.padding
        else:
            width = self.width - offset
        height = header_height + 2 * self.padding + len(self.lines) * self.line_step

        body = Rectangle(
            width,
            height,
            corner_radius=self.corner_radius,
            fill_color=self.bg_color,
            pos=(0.0, 0.0),
            anchor="top-left",
        )
        members: list[Element] = _with_hard_shadow(body)
        if self.title is not None:
            members.append(
                Rectangle(
                    width,
                    header_height,
                    corner_radius={
                        "top-left": corner(self.corner_radius, "top-left"),
                        "top-right": corner(self.corner_radius, "top-right"),
                    },
                    fill_color=self.header_bg_color,
                    pos=(0.0, 0.0),
                    anchor="top-left",
                )
            )
            members.append(
                Text(
                    self.title,
                    font=self.font,
                    fontsize=self.fontsize,
                    weight=self.fontweight,
                    fill_color=self.title_color,
                    pos=(self.padding, -header_height / 2),
                    anchor="center-left",
                )
            )
            radius = 0.07
            for index, color in enumerate(
                ("cutout.mint", "cutout.lime", "cutout.frame")
            ):
                members.append(
                    Circle(
                        radius,
                        fill_color=color,
                        pos=(
                            width - self.padding - radius - index * 3.2 * radius,
                            -header_height / 2,
                        ),
                    )
                )

        for index, leaves in enumerate(self.lines):
            top_y = (
                -header_height
                - self.padding
                - index * self.line_step
                - (self.line_step - self.cap_height) / 2
            )
            if self.numbers:
                number = Text(
                    str(self.numbers_start + index),
                    font=self.font,
                    fontsize=self.fontsize,
                    weight=self.fontweight,
                    fill_color=self.numbers_color,
                    pos=(code_x - 1.5 * self.char_width, top_y),
                    anchor="top-right",
                )
                members.append(number)
                self.reveal_segments[self.line_segments[index]].append(number)
            if leaves:
                text_line = Text(
                    None,
                    font=self.font,
                    fontsize=self.fontsize,
                    weight=self.fontweight,
                    fill_color=self.color,
                    pos=(code_x, top_y),
                    anchor="top-left",
                )
                text_line.take_children(leaves)
                members.append(text_line)
        return members


class CutoutTable(Table):
    """A :class:`Table` with a hard shadow under it. Parameters as
    :class:`~mate.elements.table.Table`.
    """

    def build_fills(self) -> list[Element]:
        offset = config.get("cutout.shadow_offset")
        shadow = Rectangle(
            self.column_edges[-1],
            -self.row_edges[-1],
            corner_radius=self.corner_radius,
            fill_color="cutout.ink",
            pos=(offset, -offset),
            anchor="top-left",
        )
        return [shadow] + super().build_fills()


class PresentationTemplate(PresentationTemplateBase):
    title_sticker_room = 1.6  # width kept free of the title for the top-right sticker
    fonts = ["Albert Sans", "League Gothic", "Martian Mono"]
    directive_properties = {
        "section": "open a numbered section slide with this title and print it in "
        "a tab on every later slide; a 'subtitle' goes under the title",
    }

    commands = {
        "card": "a card spanning the region's width",
        "pill": "a pill label",
        "statement": "a line in big condensed caps",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#161514",
                "darkest_gray": "#2a2825",
                "darker_gray": "#3d3a35",
                "dark_gray": "#5b574f",
                "gray": "#9c978c",
                "lighter_gray": "#cbc7bc",
                "lightest_gray": "#d9d5cb",
                "white": "#fbfaf5",
                "red": "#e0452a",
                "orange": "#ee8a2f",
                "yellow": "#e3bd2f",
                "green": "#2f9a5f",
                "aqua": "#2a9c96",
                "blue": "#3d5ce6",
                "purple": "#8a4fd0",
                "cutout.paper": "#e4e1d8",
                "cutout.frame": "#f04e23",
                "cutout.cover": "#f04e23",
                "cutout.cover_grid": "#d13d16",
                "cutout.ink": "#161514",
                "cutout.card": "#fbfaf5",
                "cutout.lime": "#d2f24a",
                "cutout.blue": "#7d97ff",
                "cutout.mint": "#8fdcc0",
            }
        )

        text_font = "Albert Sans"
        caps_font = "League Gothic"
        config.set_multiple(
            {
                "cutout.frame_width": 0.45,
                "cutout.outline_width": 0.05,
                "cutout.shadow_offset": 0.11,
                "cutout.image_corner_radius": 0.16,
                "cutout.accents": [
                    "cutout.lime",
                    "cutout.blue",
                    "cutout.mint",
                    "cutout.frame",
                ],
                "text.font": text_font,
                "text.fontsize": 12.0,
                "text.line_gap": 0.18,
                "title.font": caps_font,
                "title.fontweight": "regular",
                "title.fontsize": 32.0,
                "title.fit_min_scale": 0.45,
                "subtitle.font": text_font,
                "subtitle.fontsize": 12.0,
                "subtitle.color": "dark_gray",
                "h3.font": caps_font,
                "h3.fontweight": "regular",
                "h3.fontsize": 20.0,
                "h4.font": text_font,
                "h4.fontsize": 12.0,
                "h5.font": text_font,
                "h5.fontsize": 11.0,
                "h6.font": text_font,
                "h6.fontsize": 10.0,
                "cover.title.font": caps_font,
                "cover.title.fontweight": "regular",
                "cover.title.fontsize": 50.0,
                "cover.subtitle.font": text_font,
                "cover.subtitle.fontweight": "bold",
                "cover.subtitle.fontsize": 12.0,
                "cover.author.font": text_font,
                "cover.author.fontweight": "bold",
                "cover.author.fontsize": 11.0,
                "code.font": "Martian Mono",
                "typst.preamble": "#set text(features: (calt: 0))",
                "code.fontsize": 8.5,
                "code.line_height": 1.2,
                "code.bg_color": "cutout.card",
                "code.header_bg_color": "cutout.ink",
                "code.title_color": "cutout.card",
                "code.numbers_color": "gray",
                "code.corner_radius": 0.16,
                "code.padding": 0.28,
                "code.theme": {
                    "keyword": {"color": "blue", "weight": "bold"},
                    "string": {"color": "green"},
                    "comment": {"color": "gray"},
                    "number": {"color": "red"},
                    "function": {"color": "purple"},
                    "builtin": {"color": "aqua"},
                    "decorator": {"color": "orange"},
                },
                "code.inline.font": "Martian Mono",
                "code.inline.bg_color": "cutout.card",
                "table.fontsize": 11.0,
                "table.header_color": "cutout.card",
                "table.header_bg_color": "cutout.ink",
                "table.bg_color": "cutout.card",
                "table.rules": "grid",
                "table.rule_color": "cutout.ink",
                "table.outer_rule_width": 0.05,
                "table.inner_rule_width": 0.02,
                "table.corner_radius": 0.16,
                "table.padding_x": 0.32,
                "table.padding_y": 0.17,
                "list.bullet.symbols": ["outlined_square", "dash", "square_outline"],
                "list.bullet.scale": 0.8,
                "footer.font": caps_font,
                "footer.fontsize": 15.0,
                "footer.color": "black",
            }
        )
        self.bullet_symbols["outlined_square"] = _bullet_outlined_square

        self._section: str | None = None
        self._section_number = 0
        self._slide_kind: str | None = None
        self._framed: list[Pill | Card | FramedImage] = []

    def setup_layout(self) -> None:
        left, right, top, bottom = _panel_edges()
        side = 0.95
        title_top = top - 0.47
        title_bottom = top - 1.95
        content_top = title_bottom - 0.27
        content_bottom = bottom + 0.6
        self.layout.get("title").set_center(
            ((left + right) / 2, (title_top + title_bottom) / 2)
        ).set_width(right - left - 2 * side).set_height(
            title_top - title_bottom
        ).set_anchor_default("bottom-left")
        self.layout.get("content").set_center(
            ((left + right) / 2, (content_top + content_bottom) / 2)
        ).set_width(right - left - 2 * side).set_height(content_top - content_bottom)

    # --- Slide hooks --------------------------------------------------------
    def on_slide_start(self) -> None:
        """Clear the slide kind and the outlined pieces of the last slide."""
        self._slide_kind = None
        self._framed = []

    def on_slide_arranged(self) -> None:
        """Draw the boxes of the slide's pills, cards and images around their
        measured contents, the floating pills measured in one pass.
        """
        floating = [
            el.label for el in self._framed if isinstance(el, Pill) and el.floating
        ]
        if floating:
            measure_all(floating)
        for el in self._framed:
            el.add_frame()

    # --- Directives ---------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Open a section slide on ``section:``, then run the base handling."""
        section = directive.get("section")
        if section is not None:
            self._section = str(section)
            self._section_number += 1
            self.new_slide(counted=False)
            self._slide_kind = "section"
            subtitle = directive.get("subtitle")
            if isinstance(subtitle, (list, tuple)):
                subtitle = "\\\n".join(str(item) for item in subtitle)
            self._add_section_page(
                self._section, None if subtitle is None else str(subtitle)
            )
            self.end_slide()
        super().on_directive(directive)

    def _add_section_page(self, title: str, subtitle: str | None) -> Group:
        """Build a section slide: the number in an outlined box, the title in
        big condensed caps and the subtitle, flush left.

        The title shrinks to fit 0.42 of the panel's height.
        """
        left, right, top, bottom = _panel_edges()
        number = f"{self._section_number:02d}"
        fontsize = 64
        box_height = fontsize * _PT_TO_CM * 1.05
        box_width = box_height * 1.35
        box = Rectangle(box_width, box_height, fill_color="cutout.lime", pos=(0, 0))
        number_box = Group(
            _with_hard_shadow(box)
            + [
                Text(
                    number,
                    font=config.get("title.font"),
                    fontsize=fontsize,
                    weight=config.get("title.fontweight"),
                    fill_color="cutout.ink",
                    pos=(0, 0),
                )
            ]
        )
        number_box.rotate(-4, pivot=(0, 0))
        title_el = Text(
            title,
            font=config.get("title.font"),
            fontsize=52,
            weight=config.get("title.fontweight"),
            case="upper",
            line_gap=0.15,
            max_width=(right - left) * 0.64,
            fill_color=config.get("title.color"),
        )
        self.fit_text_height([title_el], 0.42 * (top - bottom))
        stack: list[Element] = [number_box, title_el]
        if subtitle is not None:
            stack.append(
                Text(
                    subtitle,
                    font=config.get("subtitle.font"),
                    fontsize=1.15 * config.get("subtitle.fontsize"),
                    weight=config.get("subtitle.fontweight"),
                    fill_color=config.get("subtitle.color"),
                    max_width=(right - left) * 0.55,
                )
            )
        arrange(stack, pos=(left + 1.2, 0.25), anchor="center-left", gap=0.45)
        members = Group(stack)
        self.current_slide.add(members)
        return members

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return a copy of the backdrop of the current kind of slide."""
        slide = self.current_slide
        if slide.is_cover:
            kind = "cover"
        elif self._slide_kind == "section":
            kind = "section"
        else:
            kind = f"page_{(slide.number or 0) % 3}"
        return self._backdrop(kind).copy()

    @functools.cache
    def _backdrop(self, kind: str) -> Group:
        """Return a slide backdrop: the flat cover, or the framed panel with
        the stickers of ``kind``.
        """
        W, H = config.slide_width, config.slide_height
        group = Group(anchor="top-left")
        if kind == "cover":
            group.add(Rectangle(W, H, fill_color="cutout.cover"))
            step = 0.75
            for i in range(1, math.ceil(W / step)):
                x = -W / 2 + i * step
                group.add(
                    Line(
                        (x, -H / 2),
                        (x, H / 2),
                        stroke_color="cutout.cover_grid",
                        stroke_width=0.018,
                    )
                )
            for i in range(1, math.ceil(H / step)):
                y = -H / 2 + i * step
                group.add(
                    Line(
                        (-W / 2, y),
                        (W / 2, y),
                        stroke_color="cutout.cover_grid",
                        stroke_width=0.018,
                    )
                )
        else:
            left, right, top, bottom = _panel_edges()
            group.add(Rectangle(W, H, fill_color="cutout.frame"))
            panel = Rectangle(
                right - left, top - bottom, fill_color="cutout.paper", pos=(0, 0)
            )
            for el in _with_hard_shadow(panel):
                group.add(el)
        for shape in self._stickers(kind):
            for el in _with_hard_shadow(shape):
                group.add(el)
        return group

    def _stickers(self, kind: str) -> list[Drawable]:
        """Return the flat shapes pinned over the corners of a ``kind`` backdrop."""
        W, H = config.slide_width, config.slide_height
        left, right, top, bottom = _panel_edges()
        if kind == "cover":
            return [
                _quarter_ring((W / 2, H / 2), 2.5, 1.25, 180, "cutout.lime"),
                Rectangle(
                    1.5,
                    1.5,
                    corner_radius=0.32,
                    fill_color="cutout.blue",
                    pos=(W / 2 - 1.0, -H / 2 + 0.95),
                ).rotate(14),
                Circle(
                    0.42, fill_color="cutout.mint", pos=(W / 2 - 2.35, -H / 2 + 0.4)
                ),
            ]
        if kind == "section":
            return [
                _half_disc((right + 0.05, -0.4), 2.3, 90, "cutout.blue"),
                Circle(0.55, fill_color="cutout.lime", pos=(right - 3.1, 2.4)),
                _quarter_ring((left, bottom), 1.1, 0.55, 0, "cutout.mint"),
                Rectangle(
                    0.7,
                    1.9,
                    corner_radius={"bottom-left": 0.35, "bottom-right": 0.35},
                    fill_color="cutout.lime",
                    pos=(right - 1.2, top + 0.35),
                ),
            ]
        if kind == "page_0":
            return [
                _half_disc((right - 2.0, top + 0.2), 0.95, 180, "cutout.lime"),
                Rectangle(
                    0.72,
                    0.72,
                    corner_radius=0.16,
                    fill_color="cutout.blue",
                    pos=(right + 0.02, top - 0.85),
                ).rotate(12),
                _quarter_ring((left, bottom), 0.95, 0.48, 0, "cutout.mint"),
            ]
        if kind == "page_1":
            return [
                Rectangle(
                    0.72,
                    2.0,
                    corner_radius={"bottom-left": 0.36, "bottom-right": 0.36},
                    fill_color="cutout.blue",
                    pos=(right + 0.02, top + 0.15),
                ),
                Circle(0.42, fill_color="cutout.lime", pos=(right - 1.35, top - 0.2)),
                Rectangle(
                    0.95,
                    1.7,
                    corner_radius={"top-left": 0.47, "top-right": 0.47},
                    fill_color="cutout.mint",
                    pos=(left + 0.1, bottom + 0.2),
                ),
            ]
        return [
            _quarter_ring((right, top), 1.3, 0.65, 180, "cutout.lime"),
            Circle(0.3, fill_color="cutout.mint", pos=(right - 2.05, top - 0.1)),
            Rectangle(
                0.95,
                0.95,
                corner_radius=0.22,
                fill_color="cutout.blue",
                pos=(left + 0.1, bottom + 0.15),
            ).rotate(-10),
        ]

    # --- Cover --------------------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the title as stacked, rotated bands, the subtitle
        in a pill (one line per item of a list), the authors and the date at
        the bottom, on one line when it clears the stickers of the corner, and
        the logos.
        """
        W, H = config.slide_width, config.slide_height
        left_x = -W / 2 + 1.25
        elements: list[Element] = []

        subtitle = props.get("subtitle")
        pill = None
        if subtitle:
            if not isinstance(subtitle, str):
                subtitle = "\\\n".join(subtitle)
            pill = Pill(
                subtitle,
                fill_color="cutout.lime",
                fontsize=config.get("cover.subtitle.fontsize"),
                text_color=config.get("cover.subtitle.color"),
                max_width=W * 0.75,
                pos=(left_x + 0.3, 0.0),
                anchor="top-left",
            )
        bands = self._title_bands(title, W * 0.6, [] if pill is None else [pill.label])
        if pill is not None:
            pill.add_frame()
        overlap = 0.12
        block_height = sum(height for _, _, height in bands) - overlap * (
            len(bands) - 1
        )
        if pill is not None:
            block_height += 0.55 + pill.box_height
        y = 0.15 + block_height / 2
        staggers = cycle((0.0, 0.7, 0.25, 0.95))
        angles = cycle((-2.5, 1.8, -1.2, 2.4))
        for band, band_width, band_height in bands:
            center = (left_x + next(staggers) + band_width / 2, y - band_height / 2)
            band.rotate(next(angles), pivot=(0, 0))
            band.shift(center)
            elements.append(band)
            y -= band_height - overlap
        if pill is not None:
            pill.shift((0, y - 0.55))
            elements.append(pill)

        meta = []
        for key in ("author", "date"):
            value = props.get(key)
            if value:
                meta.append(value if isinstance(value, str) else ", ".join(value))
        if meta:
            room = W / 2 - 3.1 - left_x  # up to the stickers of the corner
            style = dict(
                font=config.get("cover.author.font"),
                fontsize=config.get("cover.author.fontsize"),
                weight=config.get("cover.author.fontweight"),
                fill_color=config.get("cover.author.color"),
            )
            lines = [Text("  /  ".join(meta), **style)]
            if lines[0].get_width() > room:
                lines = [Text(part, max_width=room, **style) for part in meta]
            arrange(lines, pos=(left_x, -H / 2 + 0.8), anchor="bottom-left", gap=0.2)
            elements += lines
        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices(
                (left_x, H / 2 - 0.8), (W / 2 - 3.6, -H / 2 + 0.8)
            )
            elements += self.cover_logos(logos, frame)

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    def _title_bands(
        self, title: str, max_width: float, extra: list[Text]
    ) -> list[tuple[Group, float, float]]:
        """Return the cover title broken into bands, each a group centred at
        the origin with its width and height.

        The title breaks at spaces into the most even lines no wider than
        ``max_width``; past three lines the type shrinks until three fit.
        ``extra`` texts are measured in the same pass.
        """
        words = title.split()
        size = config.get("cover.title.fontsize")
        style = dict(
            font=config.get("cover.title.font"),
            weight=config.get("cover.title.fontweight"),
            case="upper",
        )
        runs = {
            (i, j): Text(" ".join(words[i:j]), fontsize=size, **style)
            for i in range(len(words))
            for j in range(i + 1, min(len(words), i + 6) + 1)
        }
        measure_all(list(runs.values()) + extra)
        widths = {key: run.get_width() for key, run in runs.items()}
        cap = runs[(0, 1)].get_height()

        for scale in (1.0, 0.85, 0.72, 0.6):
            lines = self._even_breaks(len(words), widths, max_width / scale)
            if len(lines) <= 3:
                break

        pad_x, pad_y = 0.38 * scale, 0.3 * scale
        bands = []
        for index, (i, j) in enumerate(lines):
            band_width = widths[(i, j)] * scale + 2 * pad_x
            band_height = cap * scale + 2 * pad_y
            inverted = index == len(lines) - 1 and len(lines) > 1
            rect = Rectangle(
                band_width,
                band_height,
                pos=(0, 0),
                fill_color="cutout.ink" if inverted else "cutout.card",
            )
            label = Text(
                " ".join(words[i:j]),
                fontsize=size * scale,
                fill_color="cutout.lime"
                if inverted
                else config.get("cover.title.color"),
                pos=(0, 0),
                **style,
            )
            bands.append(
                (Group(_with_hard_shadow(rect) + [label]), band_width, band_height)
            )
        return bands

    @staticmethod
    def _even_breaks(
        count: int, widths: dict, max_width: float
    ) -> list[tuple[int, int]]:
        """Return the word runs of the most even line breaking of ``count``
        words: each line no wider than ``max_width`` when it can be, the sum
        of squared slack the smallest.
        """
        best: list[tuple[float, list]] = [(0.0, [])] + [(math.inf, [])] * count
        for j in range(1, count + 1):
            for i in range(max(0, j - 6), j):
                width = widths[(i, j)]
                cost = (max_width - width) ** 2 if width <= max_width else 1e6 + width
                total = best[i][0] + cost
                if total < best[j][0]:
                    best[j] = (total, best[i][1] + [(i, j)])
        return best[count][1]

    # --- Title and footer ---------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title in condensed caps, the subtitle
        under it, and the running section in a tab on the panel's top edge.

        With no ``title.max_width`` the title wraps short of the region's
        right edge by :attr:`title_sticker_room`.
        """
        slide = self.current_slide
        title_region = self.layout.get("title")
        members = Group()

        if self._section:
            members.add(self._section_tab(self._section).copy())

        if slide.title is not None:
            title_width = config.get("title.max_width")
            if title_width is None:
                title_width = title_region.width - self.title_sticker_room
            title = Text(
                slide.title,
                case="upper",
                font=config.get("title.font"),
                fontsize=config.get("title.fontsize"),
                weight=config.get("title.fontweight"),
                fill_color=config.get("title.color"),
                letter_spacing=0.01,
                line_gap=0.1,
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

    @functools.cache
    def _section_tab(self, section: str) -> Pill:
        """Return the ink pill naming ``section``, centred on the panel's top
        edge at the left of the title column.

        A name past 40 characters is cut at the last space before them and
        ends in an ellipsis.
        """
        left, _, top, _ = _panel_edges()
        if len(section) > 40:
            section = section[:40].rsplit(" ", 1)[0] + "…"
        tab = Pill(
            section.upper(),
            fill_color="cutout.ink",
            text_color="cutout.card",
            fontsize=0.65 * config.get("text.fontsize"),
            pos=(left + 0.95, top),
            anchor="center-left",
        )
        measure_all([tab.label])
        tab.add_frame()
        return tab

    def add_footer(self, show_total: bool = False) -> Group:
        """Build and return the page number in a lime box with an ink outline,
        on the panel's bottom edge near the right corner.

        ``show_total`` appends ``/<total>``; asking for it without a declared
        total raises :class:`ValueError`.
        """
        if show_total and self.total_slides is None:
            raise ValueError(
                "add_footer(show_total=True) needs a declared total in the presentation"
            )
        number = self.current_slide.number
        label = f"{number}/{self.total_slides}" if show_total else f"{number:02d}"
        _, right, _, bottom = _panel_edges()
        fontsize = config.get("footer.fontsize")
        height = fontsize * _PT_TO_CM * 1.25
        width = height * 0.5 + 0.48 * fontsize * _PT_TO_CM * len(label)
        center = (right - 1.3, bottom)
        box = Rectangle(width, height, fill_color="cutout.lime", pos=center)
        return Group(
            _with_hard_shadow(box)
            + [
                Text(
                    label,
                    font=config.get("footer.font"),
                    fontsize=fontsize,
                    weight=config.get("footer.fontweight"),
                    fill_color=config.get("footer.color"),
                    pos=center,
                )
            ]
        )

    # --- Content ------------------------------------------------------------
    def add_code(
        self,
        source: str,
        language: str = "",
        options: str = "",
        region: str = "active",
        **code_kwargs,
    ) -> Code:
        """Create a :class:`CutoutCode` block and add it to a region and the slide.

        ``options`` is a code fence's verbatim property text; see
        :meth:`resolve_code_options`.
        """
        target_region, kwargs = self.resolve_code_options(
            options, region, code_kwargs, CutoutCode
        )
        el = CutoutCode(source, language=language, **kwargs)
        el.indent = self.content_indent
        self.current_slide.add(el)
        target_region.add(el)
        return el

    def add_table(
        self,
        rows: list | str,
        options: str = "",
        region: str = "active",
        **table_kwargs,
    ) -> Table:
        """Create a :class:`CutoutTable` and add it to a region and the slide.

        ``options`` is a table fence's verbatim property text; see
        :meth:`resolve_table_options`. The table stays clear of the region's
        right edge by the width of its shadow.
        """
        target_region, kwargs = self.resolve_table_options(
            options, region, table_kwargs, CutoutTable
        )
        kwargs["max_width"] -= config.get("cutout.shadow_offset")
        el = CutoutTable(rows, **kwargs)
        el.indent = self.content_indent
        self.current_slide.add(el)
        target_region.add(el)
        return el

    def add_image(
        self,
        path: str,
        region: str = "active",
        *,
        floating: bool = False,
        width: float | str | None = None,
        height: float | str | None = None,
        **image_kwargs,
    ) -> Image:
        """Create an :class:`Image` with rounded corners, an ink outline and a
        hard shadow, and add it to a region and the slide.

        The arguments are those of the base ``add_image``: ``width`` and
        ``height`` in cm or as a ``"<n>%"`` share of the region, ``floating``
        with ``pos`` / ``anchor``, ``align`` (``image.align`` by default), and
        the remaining keywords for :class:`Image`. ``corner_radius`` defaults
        to ``cutout.image_corner_radius``. Returns the image.
        """
        check_placement_options("add image", floating, image_kwargs)
        target_region = self.resolve_region(region)
        width_cm, height_cm = self.resolve_picture_extents(
            width,
            height,
            target_region,
            lambda: Image(path, crop=image_kwargs.get("crop")),
        )
        align = image_kwargs.pop("align", config.get("image.align"))
        image_kwargs.setdefault(
            "corner_radius", config.get("cutout.image_corner_radius")
        )
        image = Image(path, width=width_cm, height=height_cm, **image_kwargs)
        framed = FramedImage(image, align=align)
        framed.indent = self.content_indent
        self.current_slide.add(framed)
        if not floating:
            target_region.add(framed)
        self._framed.append(framed)
        return image

    def card(
        self,
        text: str,
        region: str = "active",
        *,
        title: str | None = None,
        height: float | str | None = None,
        **card_kwargs,
    ) -> Card:
        """Add a :class:`Card` spanning the region's width to a region and the slide.

        ``height`` is cm or a ``"<n>%"`` share of the region's height
        (``"100%"`` fills a grid cell, which lines up the cards of a row).
        The remaining keyword arguments go to :class:`Card`.
        """
        target_region = self.resolve_region(region)
        if isinstance(height, str):
            if not height.endswith("%"):
                raise ValueError(
                    f"card height {height!r}: give cm as a number or a share "
                    "of the region as '<n>%'."
                )
            height = float(height[:-1]) / 100 * target_region.height
        el = Card(
            text,
            width=target_region.width - self.content_indent,
            height=height,
            title=title,
            **card_kwargs,
        )
        el.indent = self.content_indent
        self.current_slide.add(el)
        target_region.add(el)
        if height is None:
            target_region.add(
                VSpace(
                    Card.padding
                    + config.get("cutout.shadow_offset")
                    + target_region.arrange_gap
                )
            )
        self._framed.append(el)
        return el

    def pill(
        self,
        text: str,
        region: str = "active",
        *,
        floating: bool = False,
        pos: tuple[float, float] | None = None,
        anchor: str | None = None,
        **pill_kwargs,
    ) -> Pill:
        """Add a :class:`Pill` label to a region and the slide.

        With ``floating=True`` it is left out of the region's stack, its box
        sits with its ``anchor`` (``"center"`` by default) at ``pos``, and it
        is drawn over the stacked content (``z_order`` 1 by default). The
        remaining keyword arguments go to :class:`Pill` (``tail``,
        ``fill_color``, ...).
        """
        check_placement_options("pill", floating, {"pos": pos, "anchor": anchor})
        if floating and pos is None:
            raise ValueError("pill: floating=True needs a pos=(x, y).")
        target_region = self.resolve_region(region)
        if floating:
            pill_kwargs.setdefault("z_order", 1)
        el = Pill(text, pos=pos, anchor=anchor or "center", **pill_kwargs)
        el.indent = self.content_indent + Pill.padding_x
        self.current_slide.add(el)
        if not floating:
            target_region.add(el)
        self._framed.append(el)
        return el

    def statement(self, text: str, region: str = "active", **text_kwargs) -> Text:
        """Add a line in big condensed caps to a region and the slide.

        The keyword arguments go to :class:`Text` (``fontsize``, ``align``, ...).
        """
        text_kwargs.setdefault("font", config.get("title.font"))
        text_kwargs.setdefault("fontsize", 2.2 * config.get("title.fontsize"))
        text_kwargs.setdefault("weight", config.get("title.fontweight"))
        text_kwargs.setdefault("case", "upper")
        text_kwargs.setdefault("line_gap", 0.15)
        return self.add_text(text, region, **text_kwargs)

    def add_steps(self, blocks: list, args: str) -> StepRow:
        """Render a ``markdown steps`` body, one ``- Label: note`` item per
        step, as a :class:`StepRow` spanning the region.
        """
        target_region = self._fence_region(args, "steps")
        steps = self._fence_items(blocks, "steps")
        el = StepRow(steps, width=target_region.width - self.content_indent)
        el.indent = self.content_indent
        self.current_slide.add(el)
        target_region.add(el)
        return el

    def add_stats(self, blocks: list, args: str) -> Group:
        """Render a ``markdown stats`` body, one ``- figure: note`` item per
        box, as :class:`StatBox` elements in rows of up to four across the
        region, filled in turn with the ``cutout.accents`` colors.
        """
        target_region = self._fence_region(args, "stats")
        items = self._fence_items(blocks, "stats")
        columns = len(items) if len(items) <= 4 else math.ceil(len(items) / 2)
        gap = 0.45
        width = target_region.width - self.content_indent
        box_width = (width - gap * (columns - 1)) / columns
        fills = cycle(config.get("cutout.accents"))
        rows = []
        for start in range(0, len(items), columns):
            boxes = [
                StatBox(number, note, width=box_width, fill_color=next(fills))
                for number, note in items[start : start + columns]
            ]
            arrange(boxes, pos=(0, 0), anchor="top-left", gap=gap, direction="row")
            rows.append(Group(boxes))
        members = rows[0] if len(rows) == 1 else Group(rows)
        if len(rows) > 1:
            arrange(rows, pos=(0, 0), anchor="top-left", gap=0.5)
        members.indent = self.content_indent
        self.current_slide.add(members)
        target_region.add(members)
        return members

    def _fence_region(self, args: str, fence: str) -> Region:
        """Return the region a fence's ``region=`` option names."""
        props = eval_props(args)
        region = props.pop("region", "active")
        if props:
            raise ValueError(
                f"unknown 'markdown {fence}' option(s) "
                f"{', '.join(map(repr, sorted(props)))}; valid: 'region'."
            )
        return self.resolve_region(region)

    @staticmethod
    def _fence_items(blocks: list, fence: str) -> list[tuple[str, str | None]]:
        """Return the ``(lead, note)`` pair of each item of a fence body that
        is one bullet list; an item splits at its first ``": "``.
        """
        if len(blocks) != 1 or not isinstance(blocks[0], BulletList):
            raise ValueError(
                f"a 'markdown {fence}' body is one bullet list, one "
                "'- lead: note' line per item."
            )
        items = []
        for item in blocks[0].items:
            first = item.blocks[0]
            if len(item.blocks) > 1 or not isinstance(first, Paragraph):
                raise ValueError(
                    f"a 'markdown {fence}' item is one line, '- lead: note'; "
                    "nested blocks are not read."
                )
            lead, separator, note = inlines_to_markdown(first.inlines).partition(": ")
            items.append((lead.strip(), note.strip() if separator else None))
        return items
