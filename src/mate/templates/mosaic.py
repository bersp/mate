"""Mosaic template: Dark page with geometric tiles in red, blue and cream.

Bauhaus-poster geometry on a deep green-black page. Mosaics of square modules,
each holding one primitive (a full square, a quarter disc, a half disc, a
triangle, a circle) in tomato, bone and cobalt, are generated from the index
of each slide and ``mosaic.seed``: every slide carries a drawing of its
own. The cover sets its title in a bone panel cut out of a full-slide mosaic;
a content slide carries the mosaic as a staircase in the top-right corner, a
frieze along the bottom edge or a full-height column on the right.
Colours: full palette, re-tinted for a dark page, + ``mosaic.*`` (ground,
the page and the holes of a mosaic; tomato, bone and cobalt, the module
colours, tomato also on the section eyebrow, the section numeral, the table
header and the page-number module; haze, the subtitles).
Config: ``mosaic.lowercase_titles`` sets every display line (titles,
headings, cover, section and statement lines) in lowercase;
``mosaic.seed`` draws another set of mosaics.
Directives: ``mosaic`` sets the mosaic of the content slides that follow
(``corner``, ``band``, ``side``, ``none``); ``section`` opens a section slide,
a big numeral in a tomato module beside the mosaic, and sets the running
section printed above every later title; ``statement`` opens a slide holding
one big line between two flags. ``subtitle`` goes under a section or a
statement.
Commands: ``> mosaic : "side"`` sets the mosaic of the current slide alone, as
its first line.
Fences: ``markdown columns`` sets its body in columns side by side, one per
in-body heading, a small module above each heading.
Fonts: Fredoka for display lines, Jost for text.
Footer: the page number in a tomato module at the bottom-left corner.
Defines: ``background``, ``add_cover``, ``add_title``, ``add_heading``,
``add_footer``, ``on_directive``, ``on_slide_start``, ``on_slide_arranged``,
``mosaic``, ``add_columns``.
"""

from __future__ import annotations

import functools
import math

import numpy as np

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.authoring import eval_props
from ..core.directive import Directive
from ..core.drawable import Drawable
from ..core.element import measure_all, union_bbox
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.shapes import (
    Circle,
    Close,
    CubicTo,
    Curve,
    LineTo,
    MoveTo,
    Polygon,
    Rectangle,
)
from ..elements.spacing import VSpace
from ..elements.text import Text
from ..parser import Block, Heading, inlines_to_markdown

# Handle length of the cubic Bézier closest to a quarter circle of radius 1.
_ARC = 0.5523

_MODULE_KINDS = ("square", "quarter_disc", "half_disc", "triangle", "circle")
_MODULE_KIND_WEIGHTS = (0.12, 0.27, 0.21, 0.2, 0.2)
_MOSAIC_COLORS = (
    "mosaic.ground",
    "mosaic.tomato",
    "mosaic.bone",
    "mosaic.cobalt",
)
_MOSAIC_COLOR_WEIGHTS = (0.2, 0.28, 0.22, 0.3)
_MOSAIC_PLACEMENTS = ("corner", "band", "side", "none")


def _turned(point: tuple[float, float], turn: int) -> tuple[float, float]:
    # Rotate a point of the unit cell by turn quarter turns about its centre.
    x, y = point[0] - 0.5, point[1] - 0.5
    for _ in range(turn):
        x, y = -y, x
    return x + 0.5, y + 0.5


def _module_shapes(
    kind: str,
    left: float,
    bottom: float,
    size: float,
    ground_color: str | None,
    figure_color: str,
    turn: int,
) -> list[Drawable]:
    """Return the shapes of one square module.

    The module is the square of side ``size`` whose bottom-left corner is
    ``(left, bottom)``, filled with ``ground_color`` (no fill when ``None``),
    with the figure ``kind`` drawn on it in ``figure_color`` and turned by
    ``turn`` quarter turns. A ``"square"`` module is the ground alone.
    """

    def at(x: float, y: float) -> tuple[float, float]:
        tx, ty = _turned((x, y), turn)
        return left + size * tx, bottom + size * ty

    shapes: list[Drawable] = []
    if ground_color is not None:
        shapes.append(
            Rectangle(
                size,
                size,
                pos=(left, bottom),
                anchor="bottom-left",
                fill_color=ground_color,
            )
        )
    match kind:
        case "square":
            pass
        case "quarter_disc":
            shapes.append(
                Curve(
                    [
                        MoveTo(at(0, 0)),
                        LineTo(at(1, 0)),
                        CubicTo(at(1, _ARC), at(_ARC, 1), at(0, 1)),
                        Close(),
                    ],
                    fill_color=figure_color,
                )
            )
        case "half_disc":
            handle = _ARC / 2
            shapes.append(
                Curve(
                    [
                        MoveTo(at(0, 0)),
                        LineTo(at(1, 0)),
                        CubicTo(at(1, handle), at(0.5 + handle, 0.5), at(0.5, 0.5)),
                        CubicTo(at(0.5 - handle, 0.5), at(0, handle), at(0, 0)),
                        Close(),
                    ],
                    fill_color=figure_color,
                )
            )
        case "triangle":
            shapes.append(
                Polygon([at(0, 0), at(1, 0), at(0, 1)], fill_color=figure_color)
            )
        case "circle":
            shapes.append(
                Circle(
                    0.4 * size,
                    pos=(left + size / 2, bottom + size / 2),
                    fill_color=figure_color,
                )
            )
    return shapes


def _quarter_disc_bullet(size: float, color: str) -> Drawable:
    # A quarter disc in tomato, its corner at the bottom-left.
    return Curve(
        [
            MoveTo((0, 0)),
            LineTo((size, 0)),
            CubicTo((size, _ARC * size), (_ARC * size, size), (0, size)),
            Close(),
        ],
        fill_color="mosaic.tomato",
    )


def _half_disc_bullet(size: float, color: str) -> Drawable:
    # A half disc in the text colour, its diameter standing on the left.
    radius = size / 2
    handle = _ARC * radius
    return Curve(
        [
            MoveTo((0, 0)),
            LineTo((0, size)),
            CubicTo((handle, size), (radius, radius + handle), (radius, radius)),
            CubicTo((radius, radius - handle), (handle, 0), (0, 0)),
            Close(),
        ],
        fill_color=color,
    )


class PresentationTemplate(PresentationTemplateBase):
    small_module = 0.7  # module side of the band mosaic and the footer
    corner_module = 0.85  # module side of the corner mosaic
    margin = 0.7  # distance from the slide edge to the text column
    title_dash = 0.45  # length of the rule at the slide edge beside a title
    fonts = ["Fredoka", "Jost"]
    directive_properties = {
        "mosaic": "the mosaic of later content slides: corner, band, side or none",
        "section": "open a numbered section slide and set the running section",
        "statement": "open a slide holding this one big line between two flags",
    }

    commands = {
        "mosaic": "the mosaic of this slide: corner, band, side or none",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#0f1a15",
                "darkest_gray": "#16221c",
                "darker_gray": "#26342d",
                "dark_gray": "#617068",
                "gray": "#9ba69e",
                "lighter_gray": "#c9cec4",
                "lightest_gray": "#e1e3d9",
                "white": "#f5f0e4",
                "red": "#e4553b",
                "orange": "#ec8b4b",
                "yellow": "#e8c15a",
                "green": "#72ad7f",
                "aqua": "#62b3ae",
                "blue": "#7392f2",
                "purple": "#b48ce0",
                "mosaic.ground": "#0f1a15",
                "mosaic.tomato": "#e4553b",
                "mosaic.bone": "#ece4d0",
                "mosaic.cobalt": "#3157d0",
                "mosaic.haze": "#9ba69e",
            }
        )

        display = "Fredoka"
        text = "Jost"
        config.set_multiple(
            {
                "mosaic.lowercase_titles": True,
                "mosaic.seed": 0,
                "text.font": text,
                "text.fontsize": 11.0,
                "text.color": "mosaic.bone",
                "text.line_gap": 0.16,
                "title.font": display,
                "title.fontweight": 600,
                "title.fontsize": 22.0,
                "title.color": "mosaic.bone",
                "subtitle.font": text,
                "subtitle.fontsize": 11.0,
                "subtitle.color": "mosaic.haze",
                "h3.font": display,
                "h3.fontweight": 600,
                "h3.fontsize": 14.0,
                "h3.color": "mosaic.bone",
                "h4.font": display,
                "h4.fontweight": 600,
                "h4.fontsize": 12.0,
                "h4.color": "mosaic.bone",
                "h5.font": display,
                "h5.fontweight": 600,
                "h5.fontsize": 11.0,
                "h5.color": "mosaic.bone",
                "h6.font": display,
                "h6.fontweight": 600,
                "h6.fontsize": 11.0,
                "h6.color": "mosaic.haze",
                "cover.title.font": display,
                "cover.title.fontweight": 700,
                "cover.title.fontsize": 40.0,
                "cover.title.color": "mosaic.ground",
                "cover.subtitle.font": text,
                "cover.subtitle.fontsize": 12.0,
                "cover.subtitle.color": "mosaic.ground",
                "cover.author.font": text,
                "cover.author.fontweight": 600,
                "cover.author.fontsize": 9.0,
                "cover.author.color": "mosaic.ground",
                "math.fontsize": 11.0,
                "math.color": "mosaic.bone",
                "table.fontsize": 10.0,
                "table.header_fontweight": 600,
                "table.header_color": "mosaic.ground",
                "table.header_bg_color": "mosaic.tomato",
                "table.rules": "rows",
                "table.rule_color": "darker_gray",
                "table.outer_rule_width": 0.02,
                "table.inner_rule_width": 0.015,
                "table.padding_x": 0.35,
                "table.padding_y": 0.2,
                "list.bullet.symbols": ["quarter_disc", "half_disc", "square_outline"],
                "list.bullet.scale": 0.8,
                "list.bullet.gap": 0.25,
                "footer.font": display,
                "footer.fontweight": 700,
                "footer.fontsize": 8.0,
                "footer.color": "mosaic.ground",
            }
        )
        self.bullet_symbols["quarter_disc"] = _quarter_disc_bullet
        self.bullet_symbols["half_disc"] = _half_disc_bullet

        self._mosaic_placement = "corner"
        self._slide_placement = "corner"
        self._section: str | None = None
        self._section_number = 0
        self._directive_slide: str | None = None
        self._title_text: Text | None = None
        # Each ``markdown columns`` fence of the open slide: the spacer holding
        # its room in the region it splits, the gap the spacer holds above the
        # row, and the column regions.
        self._column_rows: list[tuple[VSpace, float, list[Region]]] = []

    def setup_layout(self) -> None:
        W, H = config.slide_width, config.slide_height
        # The title region runs from the slide edge, where the title rule
        # starts, to the left of the widest mosaic; its texts keep to the
        # content's left edge.
        right = W / 2 - 4 * self.corner_module - 0.4
        top, bottom = H / 2 - 0.35, H / 2 - 2.4
        self.layout.get("title").set_center(
            ((right - W / 2) / 2, (top + bottom) / 2)
        ).set_width(right + W / 2).set_height(top - bottom).set_anchor_default(
            "bottom-left"
        ).set_arrange_gap(0.25)
        self.layout.get("content").set_arrange_gap(0.3)
        self._frame_content()

    # --- Slide kinds --------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Set the mosaic of later content slides, open a section or a
        statement slide, then run the base directive handling.
        """
        placement = directive.get("mosaic")
        if placement is not None:
            self._check_placement(placement, f"'mosaic: {placement}'")
            self._mosaic_placement = placement

        subtitle = directive.get("subtitle")
        section = directive.get("section")
        if section is not None:
            self._section = str(section)
            self._section_number += 1
            self._open_directive_slide("section")
            self._add_section(self._section, self._section_number, subtitle)
            self._close_directive_slide()

        statement = directive.get("statement")
        if statement is not None:
            self._open_directive_slide("statement")
            self._add_statement(str(statement), subtitle)
            self._close_directive_slide()

        super().on_directive(directive)

    def on_slide_start(self) -> None:
        self._title_text = None
        self._column_rows = []
        self._slide_placement = self._mosaic_placement
        self._frame_content()

    def mosaic(self, placement: str) -> None:
        """Set the mosaic of the current slide: ``"corner"``, ``"band"``,
        ``"side"`` or ``"none"``.

        The first line of the slide: the placement sets the size of the
        content region, and a text takes its wrap width when it is added. The
        ``mosaic`` directive property sets the mosaic of every later slide.
        """
        self._check_placement(placement, f"'> mosaic : {placement!r}'")
        self.check_first_line("mosaic")
        self._slide_placement = placement
        self._frame_content()

    @staticmethod
    def _check_placement(placement: str, written: str) -> None:
        if placement not in _MOSAIC_PLACEMENTS:
            raise ValueError(
                f"{written} is not a mosaic placement; use one of "
                f"{', '.join(_MOSAIC_PLACEMENTS)}"
            )

    def _open_directive_slide(self, kind: str) -> None:
        self._directive_slide = kind
        self.new_slide(counted=False)

    def _close_directive_slide(self) -> None:
        self.end_slide()
        self._directive_slide = None

    def _frame_content(self) -> None:
        """Fit the content region around the mosaic of the current slide."""
        W, H = config.slide_width, config.slide_height
        left = -W / 2 + self.margin
        right = W / 2 - self.margin
        top = self.layout.get("title").bottom.y - 0.55
        bottom = -H / 2 + 0.5
        if self._slide_placement == "side":
            right = W / 2 - 2 * self._side_module() - 0.6
        elif self._slide_placement == "band":
            bottom = -H / 2 + self.small_module + 0.45
        self.layout.get("content").set_center(
            ((left + right) / 2, (top + bottom) / 2)
        ).set_width(right - left).set_height(top - bottom)

    @staticmethod
    def _side_module() -> float:
        return config.slide_height / 6

    @staticmethod
    def _large_module() -> float:
        return config.slide_height / 4

    @staticmethod
    def _display_case() -> str | None:
        return "lower" if config.get("mosaic.lowercase_titles") else None

    @staticmethod
    def _lines(value: str | list[str] | None) -> list[str]:
        """Return a directive value of one or several lines as a list."""
        if value is None:
            return []
        if isinstance(value, (list, tuple)):
            return [str(item) for item in value]
        return [str(value)]

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return the page, and the mosaic of the current kind of slide."""
        W, H = config.slide_width, config.slide_height
        rng = np.random.default_rng([config.get("mosaic.seed"), len(self.slides)])
        group = Group(anchor="top-left")
        group.add(Rectangle(W, H, fill_color="mosaic.ground"))

        if self.current_slide.is_cover:
            shapes = self._cover_mosaic(rng)
        elif self._directive_slide == "section":
            shapes = self._section_mosaic(rng)
        elif self._directive_slide == "statement":
            shapes = self._statement_flags(rng)
        else:
            shapes = self._content_mosaic(rng)
        for shape in shapes:
            group.add(shape)
        return group

    def _mosaic(
        self,
        cells: set[tuple[int, int]],
        left: float,
        top: float,
        size: float,
        rng: np.random.Generator,
        *,
        double_chance: float = 0.0,
        holes: bool = False,
    ) -> list[Drawable]:
        """Return the shapes of a mosaic of modules of side ``size`` over ``cells``.

        Each cell is a ``(row, column)`` pair counted down and right from the
        cell whose top-left corner is ``(left, top)``. With ``double_chance``,
        a module whose 2 x 2 block of cells is free spans the block with that
        probability. Neighbouring modules never share a ground colour; with
        ``holes``, a module may take the page colour as its ground.
        """
        shapes: list[Drawable] = []
        grounds: dict[tuple[int, int], str] = {}
        free = set(cells)
        for row, col in sorted(cells):
            if (row, col) not in free:
                continue
            block = {(row, col), (row, col + 1), (row + 1, col), (row + 1, col + 1)}
            if double_chance and block <= free and rng.random() < double_chance:
                span = 2
            else:
                span = 1
                block = {(row, col)}
            free -= block

            taken = {grounds.get((row - 1, col)), grounds.get((row, col - 1))}
            if not holes:
                taken.add("mosaic.ground")
            ground = self._pick_color(rng, exclude=taken)
            figure = self._pick_color(rng, exclude={ground})
            for cell in block:
                grounds[cell] = ground
            kind = _MODULE_KINDS[rng.choice(len(_MODULE_KINDS), p=_MODULE_KIND_WEIGHTS)]
            shapes += _module_shapes(
                kind,
                left + col * size,
                top - (row + span) * size,
                span * size,
                ground,
                figure,
                int(rng.integers(4)),
            )
        return shapes

    @staticmethod
    def _pick_color(rng: np.random.Generator, exclude: set) -> str:
        weights = np.array(
            [
                0.0 if c in exclude else w
                for c, w in zip(_MOSAIC_COLORS, _MOSAIC_COLOR_WEIGHTS)
            ]
        )
        return _MOSAIC_COLORS[
            rng.choice(len(_MOSAIC_COLORS), p=weights / weights.sum())
        ]

    def _content_mosaic(self, rng: np.random.Generator) -> list[Drawable]:
        W, H = config.slide_width, config.slide_height
        match self._slide_placement:
            case "corner":
                size = self.corner_module
                cells = {(0, 0), (0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)}
                return self._mosaic(cells, W / 2 - 4 * size, H / 2, size, rng)
            case "band":
                size = self.small_module
                left = -W / 2 + (size if config.get("footer.show") else 0.0)
                count = math.ceil((W / 2 - left) / size)
                cells = {(0, col) for col in range(count)}
                return self._mosaic(cells, left, -H / 2 + size, size, rng)
            case "side":
                side = self._side_module()
                cells = {(row, col) for row in range(6) for col in range(2)}
                return self._mosaic(
                    cells, W / 2 - 2 * side, H / 2, side, rng, double_chance=0.3
                )
        return []

    def _cover_module(self) -> float:
        """Return the side of the cover's modules: seven span the slide."""
        return config.slide_width / 7

    def _cover_frame(self) -> tuple[float, float, float, float]:
        """Return the left, top, right and bottom edges of the cover's title panel."""
        L = self._cover_module()
        left = -config.slide_width / 2 + L / 2
        return left, L, left + 5 * L, -L

    def _cover_mosaic(self, rng: np.random.Generator) -> list[Drawable]:
        W = config.slide_width
        L = self._cover_module()
        panel_left, panel_top, panel_right, panel_bottom = self._cover_frame()
        cells = {
            (row, col)
            for row in range(4)
            for col in range(7)
            if not (row in (1, 2) and col < 6)
        }
        shapes = self._mosaic(cells, -W / 2, 2 * L, L, rng, holes=True)
        shapes.append(
            Rectangle(
                panel_right - panel_left,
                panel_top - panel_bottom,
                pos=(panel_left, panel_top),
                anchor="top-left",
                fill_color="mosaic.bone",
            )
        )
        # An arch of the panel's colour hangs from its right half.
        shapes += _module_shapes(
            "half_disc",
            panel_right - 2 * L,
            panel_bottom - 2 * L,
            2 * L,
            None,
            "mosaic.bone",
            2,
        )
        return shapes

    def _section_mosaic(self, rng: np.random.Generator) -> list[Drawable]:
        W, H = config.slide_width, config.slide_height
        L = self._large_module()
        cells = {(row, col) for row in range(4) for col in range(2)} | {(3, -1)}
        return self._mosaic(cells, W / 2 - 2 * L, H / 2, L, rng, holes=True)

    def _statement_flags(self, rng: np.random.Generator) -> list[Drawable]:
        W = config.slide_width
        width, height = 3.4, 2.04
        shapes: list[Drawable] = []
        triad = ["mosaic.tomato", "mosaic.bone", "mosaic.cobalt"]
        for side in (-1, 1):
            ground, wedge, disc = (triad[i] for i in rng.permutation(3))
            edge = side * W / 2
            inner = edge - side * width
            shapes.append(
                Rectangle(width, height, pos=((edge + inner) / 2, 0), fill_color=ground)
            )
            shapes.append(
                Polygon(
                    [
                        (edge, height / 2),
                        (edge, -height / 2),
                        (edge - side * width / 2, 0),
                    ],
                    fill_color=wedge,
                )
            )
            shapes.append(
                Circle(
                    height * 0.4, pos=(inner + side * height / 2, 0), fill_color=disc
                )
            )
        return shapes

    # --- Cover --------------------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover in the bone panel of the mosaic: the title and one
        line per subtitle, and at the bottom of the panel the authors on one
        line, the date under them and the logos.
        """
        panel_left, panel_top, panel_right, panel_bottom = self._cover_frame()
        pad = 0.6
        left = panel_left + pad
        width = panel_right - panel_left - 2 * pad
        gap = 0.3

        meta = [
            Text(
                line,
                case="lower",
                font=config.get("cover.author.font"),
                fontsize=config.get("cover.author.fontsize"),
                weight=config.get("cover.author.fontweight"),
                fill_color=config.get("cover.author.color"),
                letter_spacing=0.08,
                max_width=width,
            )
            for line in (
                ", ".join(self._lines(props.get("author"))),
                ", ".join(self._lines(props.get("date"))),
            )
            if line
        ]
        title_el = Text(
            title,
            case=self._display_case(),
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            max_width=width,
        )
        subtitles = [
            Text(
                line,
                font=config.get("cover.subtitle.font"),
                fontsize=config.get("cover.subtitle.fontsize"),
                weight=config.get("cover.subtitle.fontweight"),
                fill_color=config.get("cover.subtitle.color"),
                max_width=width,
            )
            for line in self._lines(props.get("subtitle"))
        ]
        measure_all([*meta, title_el, *subtitles])

        stack_bottom = panel_bottom + 0.45
        if meta:
            arrange(meta, pos=(left, stack_bottom), anchor="bottom-left", gap=0.15)
            stack_bottom += union_bbox(meta)[3] + 0.4
        stack_top = panel_top - 0.35
        room = stack_top - stack_bottom - sum(el.get_height() + gap for el in subtitles)
        self.fit_text_height([title_el], room, 0.5)
        stack = [title_el, *subtitles]
        arrange(
            stack,
            pos=(left, (stack_top + stack_bottom) / 2),
            anchor="center-left",
            gap=gap,
        )

        elements = [*stack, *meta]
        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices(
                (left, panel_top - 0.45), (panel_right - pad, panel_bottom + 0.45)
            )
            elements += self.cover_logos(logos, frame)

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    # --- Section and statement slides ---------------------------------------
    def _add_section(
        self, title: str, number: int, subtitle: str | list[str] | None
    ) -> None:
        """Build a section slide: the numeral in a tomato module beside the
        mosaic, the title right-aligned against it, the subtitle below.
        """
        W, H = config.slide_width, config.slide_height
        L = self._large_module()
        cell_left = W / 2 - 3 * L
        cell_top = H / 2 - L
        text_right = cell_left - 0.6
        text_width = text_right - (-W / 2 + 0.9)

        title_el = Text(
            title,
            case=self._display_case(),
            font=config.get("title.font"),
            fontsize=32,
            weight=700,
            fill_color=config.get("title.color"),
            max_width=text_width,
            text_align="right",
            pos=(text_right, cell_top - L),
            anchor="bottom-right",
        )
        self.fit_text_height([title_el], H / 2 - 0.5 - (cell_top - L))
        elements = [
            Rectangle(
                L,
                L,
                pos=(cell_left, cell_top),
                anchor="top-left",
                fill_color="mosaic.tomato",
            ),
            Text(
                f"{number:02d}",
                font=config.get("title.font"),
                fontsize=46,
                weight=700,
                fill_color="mosaic.bone",
                pos=(cell_left + L / 2, cell_top - L / 2),
            ),
            title_el,
        ]
        lines = self._lines(subtitle)
        if lines:
            elements.append(
                Text(
                    ", ".join(lines),
                    font=config.get("subtitle.font"),
                    fontsize=config.get("subtitle.fontsize"),
                    fill_color=config.get("subtitle.color"),
                    max_width=min(text_width, 6.5),
                    text_align="right",
                    pos=(text_right, cell_top - L - 0.5),
                    anchor="top-right",
                )
            )
        self.current_slide.add(Group(children=elements))

    def _add_statement(self, statement: str, subtitle: str | list[str] | None) -> None:
        """Build a statement slide: one big line between the two flags, the
        subtitle in tomato below it.
        """
        W, H = config.slide_width, config.slide_height
        statement_el = Text(
            statement,
            case=self._display_case(),
            font=config.get("title.font"),
            fontsize=44,
            weight=700,
            fill_color=config.get("title.color"),
            max_width=W - 2 * 3.4 - 1.0,
            line_gap=0.4,
            text_align="center",
        )
        stack = [statement_el]
        lines = self._lines(subtitle)
        if lines:
            stack += [
                VSpace(0.9),
                Text(
                    ", ".join(lines),
                    font=config.get("text.font"),
                    fontsize=12,
                    fill_color="mosaic.tomato",
                    max_width=7.5,
                    text_align="center",
                ),
            ]
        measure_all(stack)
        others = sum(el.get_height() for el in stack[1:])
        self.fit_text_height([statement_el], H - 1.4 - others)
        arrange(stack, pos=(0, 0), anchor="center")
        self.current_slide.add(Group(children=stack))

    # --- Content title ------------------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title: the running section above it and
        the subtitle below it, all three on the content's left edge.
        """
        slide = self.current_slide
        title_region = self.layout.get("title")
        width = title_region.width - self.margin

        pieces = []
        if self._section:
            pieces.append(
                Text(
                    f"{self._section_number:02d} {self._section}",
                    case="lower",
                    font=config.get("text.font"),
                    fontsize=8,
                    weight=600,
                    fill_color="mosaic.tomato",
                    letter_spacing=0.1,
                    max_width=width,
                )
            )
        if slide.title is not None:
            self._title_text = Text(
                slide.title,
                case=self._display_case(),
                font=config.get("title.font"),
                fontsize=config.get("title.fontsize"),
                weight=config.get("title.fontweight"),
                fill_color=config.get("title.color"),
                max_width=config.get("title.max_width") or width,
            )
            pieces.append(self._title_text)
            slide.title_text = self._title_text
        if slide.subtitle is not None:
            pieces.append(
                Text(
                    slide.subtitle,
                    font=config.get("subtitle.font"),
                    fontsize=config.get("subtitle.fontsize"),
                    weight=config.get("subtitle.fontweight"),
                    fill_color=config.get("subtitle.color"),
                    max_width=config.get("subtitle.max_width") or width,
                )
            )

        members = Group()
        for piece in pieces:
            piece.indent = self.margin
            title_region.add(piece)
            members.add(piece)
        slide.add(members)
        return members

    def on_slide_arranged(self) -> None:
        """Draw the rule from the slide edge beside the first line of the
        title, and move each ``markdown columns`` row down to its room.
        """
        if self._title_text is not None:
            title = self._title_text
            _, y, _, h = title.get_bbox()
            configured = config.get("title.fontsize")
            cap = self._cap_height_of(title.font, configured, title.weight)
            cap *= title.get_fontsize() / configured
            self.current_slide.add(
                Rectangle(
                    self.title_dash,
                    0.11,
                    pos=(-config.slide_width / 2, y + h / 2 - 0.62 * cap),
                    anchor="center-left",
                    fill_color="mosaic.bone",
                )
            )
        for spacer, gap_above, column_regions in self._column_rows:
            _, y, _, h = spacer.get_bbox()
            for column in column_regions:
                drop = y + h / 2 - gap_above - column.top.y
                for el in column.elements:
                    el.shift((0, drop))

    @functools.cache
    def _cap_height_of(self, font: str, fontsize: float, weight: str | int) -> float:
        """Return the measured height of a one-line text in this face."""
        probe = Text("H", font=font, fontsize=fontsize, weight=weight)
        measure_all([probe])
        return probe.get_height()

    def add_heading(self, level: int, text: str) -> Text:
        """Render an in-body heading in the display face, lowercase under
        ``mosaic.lowercase_titles``.
        """
        heading = super().add_heading(level, text)
        case = self._display_case()
        if case is not None:
            heading.set_case(case)
        return heading

    # --- Footer -------------------------------------------------------------
    def add_footer(self, show_total: bool = False) -> Group:
        """Build the current slide's footer: the page number in a tomato module
        at the bottom-left corner.
        """
        W, H = config.slide_width, config.slide_height
        size = self.small_module
        number = self.current_slide.number
        if show_total and self.total_slides is None:
            raise ValueError(
                "add_footer(show_total=True) needs a declared total in the presentation"
            )
        label = f"{number}/{self.total_slides}" if show_total else str(number)

        module = Rectangle(
            size,
            size,
            pos=(-W / 2, -H / 2),
            anchor="bottom-left",
            fill_color="mosaic.tomato",
        )
        label_el = Text(
            label,
            font=config.get("footer.font"),
            fontsize=config.get("footer.fontsize"),
            weight=config.get("footer.fontweight"),
            fill_color=config.get("footer.color"),
            pos=(-W / 2 + size / 2, -H / 2 + size / 2),
        )
        return Group(children=[module, label_el])

    # --- Columns ------------------------------------------------------------
    def add_columns(self, blocks: list[Block], args: str) -> None:
        """Render a ``markdown columns`` body as side-by-side columns.

        Every in-body heading of the body opens a column: a small module on
        top, the heading under it, and the blocks up to the next heading
        below. The columns share the width of the region they split
        (``region=``, the active one by default) and take their place in its
        stack, after what comes before the fence and before what comes after
        it.
        """
        props = eval_props(args)
        region = props.pop("region", "active")
        if props:
            raise ValueError(
                f"unknown 'markdown columns' option(s) {', '.join(map(repr, props))}; "
                "valid: 'region'"
            )
        columns: list[tuple[Heading, list[Block]]] = []
        for block in blocks:
            if isinstance(block, Heading):
                columns.append((block, []))
            elif not columns:
                raise ValueError(
                    "a 'markdown columns' body opens with a heading ('### Name'): "
                    "each heading starts a column"
                )
            else:
                columns[-1][1].append(block)
        if not columns:
            raise ValueError("a 'markdown columns' body holds no heading, so no column")

        parent = self.resolve_region(region)
        gap_above = parent.arrange_gap if parent.elements else 0.0
        row = len(self._column_rows) + 1
        labels = [f"columns_{row}_{index + 1}" for index in range(len(columns))]
        cells = parent.grid([labels], hgap=0.7)
        for label, cell in cells.items():
            cell.set_anchor("top-left")
            self.layout.add(label, cell)
        for index, (label, (heading, body)) in enumerate(zip(labels, columns)):
            role = f"h{min(max(heading.level, 3), 6)}"
            self.add_element(Group(children=self._column_module(index)), region=label)
            self.add_text(
                inlines_to_markdown(heading.inlines),
                region=label,
                case=self._display_case(),
                font=config.get(f"{role}.font"),
                fontsize=config.get(f"{role}.fontsize"),
                weight=config.get(f"{role}.fontweight"),
                fill_color=config.get(f"{role}.color"),
            )
            self.add_fragment(body, f"region={label!r}")

        column_regions = [cells[label] for label in labels]
        measure_all(el for cell in column_regions for el in cell.elements)
        for cell in column_regions:
            cell.arrange()
        height = max(union_bbox(cell.elements)[3] for cell in column_regions)
        spacer = VSpace(gap_above + height + parent.arrange_gap)
        parent.add(spacer)
        self._column_rows.append((spacer, gap_above, column_regions))

    def _column_module(self, index: int) -> list[Drawable]:
        """Return the shapes of the small module heading column ``index``."""
        kinds = ("quarter_disc", "circle", "half_disc", "triangle")
        pairs = (
            ("mosaic.tomato", "mosaic.bone"),
            ("mosaic.cobalt", "mosaic.tomato"),
            ("mosaic.bone", "mosaic.cobalt"),
        )
        ground, figure = pairs[index % len(pairs)]
        return _module_shapes(
            kinds[index % len(kinds)], 0.0, 0.0, 0.8, ground, figure, index % 4
        )
