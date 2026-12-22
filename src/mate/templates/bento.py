"""Bento template: Rounded tiles of different sizes and colors.

A ``markdown bento`` fence lays a slide out as tiles of different spans,
packed in reading order onto a column grid. Each tile holds one kind of
content (text, a phrase, a number, an image, a chart, an icon) on a fill of its
own tone. A content slide carries a header row of two tiles (the title and the
page number) over a paper tile holding the body; a slide whose ``#`` heading is
empty gives the whole page to its body. The cover and the ``section:``
dividers are fixed mosaics. Tables and images are rounded tiles.
Colours: full palette + ``bento.*`` (page, paper, ink, ink_soft, clay,
clay_soft, pine, sage, apricot, mist).
Config: ``bento.margin``, ``bento.gutter``, ``bento.corner_radius``,
``bento.padding`` and ``bento.header_height`` set the tile geometry;
``bento.columns`` is the default column count of a bento,
``bento.tile_fontsize`` the text size inside tiles and
``bento.image_corner_radius`` the rounding of an image added to a region.
Directives: ``section`` opens a numbered section divider.
Fences: ``markdown bento : columns=N``, its body split by
``> tile : <kind>, span=, tone=, value=, path=, values=, shape=`` lines.
Fonts: Rubik.
Defines: ``background``, ``on_slide_start``, ``on_slide_arranged``,
``add_cover``, ``add_title``, ``add_footer``, ``add_image``,
``add_bento``, ``on_directive``.
"""

from __future__ import annotations

import functools
import math
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.authoring import eval_call, eval_props
from ..core.directive import Directive
from ..core.element import Element, measure_all, union_bbox
from ..core.gradient import Gradient
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.image import Image
from ..elements.shapes import Arc, Circle, Polygon, Rectangle
from ..elements.text import Text
from ..parser import Block, MethodCall, Paragraph, inlines_to_markdown

CM_PER_PT = 2.54 / 72
CAP_HEIGHT = 0.7  # Rubik cap height, in em
GLYPH_ADVANCE = 0.66  # widest mean glyph advance of Rubik ExtraBold, in em
TILE_Z = -2.0  # tile fills sit under their content
TILE_DECORATION_Z = -1.0


@dataclass(frozen=True)
class _Tone:
    fill: tuple[str, ...]  # one palette name, or two for a gradient
    text: str
    accent: str


_TONES = {
    "paper": _Tone(("bento.paper",), "bento.ink", "bento.clay"),
    "sage": _Tone(("bento.sage",), "bento.ink", "bento.pine"),
    "apricot": _Tone(("bento.apricot",), "bento.ink", "bento.clay"),
    "mist": _Tone(("bento.mist",), "bento.ink", "bento.pine"),
    "clay": _Tone(("bento.clay",), "bento.paper", "bento.paper"),
    "pine": _Tone(("bento.pine",), "bento.paper", "bento.apricot"),
    "ink": _Tone(("bento.ink",), "bento.paper", "bento.apricot"),
    "dawn": _Tone(("bento.apricot", "bento.clay_soft"), "bento.ink", "bento.ink"),
    "tide": _Tone(("bento.mist", "bento.sage"), "bento.ink", "bento.pine"),
}

# Tones a tile takes, by position, when the deck names none.
_TONE_CYCLE = (
    "paper",
    "sage",
    "clay",
    "paper",
    "mist",
    "apricot",
    "pine",
    "paper",
    "dawn",
)

_TILE_KINDS = {
    # kind: the tile options it takes besides span and tone
    "text": (),
    "phrase": (),
    "number": ("value",),
    "image": ("path",),
    "chart": ("values",),
    "icon": ("shape",),
}

_ICON_SHAPES = ("ring", "arrow", "plus", "spark", "dots")


@dataclass
class _Tile:
    kind: str
    span: tuple[int, int]
    tone: str | None
    value: str | None
    path: str | None
    values: list[float] | None
    shape: str | None


def _tile_spec(
    kind: str = "text",
    *,
    span: tuple[int, int] = (1, 1),
    tone: str | None = None,
    value: object = None,
    path: str | None = None,
    values: list[float] | None = None,
    shape: str | None = None,
) -> _Tile:
    """Return the tile one ``> tile`` line declares, checking its options."""
    if kind not in _TILE_KINDS:
        raise ValueError(f"unknown tile kind {kind!r}; kinds: {', '.join(_TILE_KINDS)}")
    given = {"value": value, "path": path, "values": values, "shape": shape}
    for option, option_value in given.items():
        if option in _TILE_KINDS[kind] and option_value is None:
            raise ValueError(f"a {kind!r} tile needs {option}=")
        if option not in _TILE_KINDS[kind] and option_value is not None:
            owner = next(k for k, options in _TILE_KINDS.items() if option in options)
            raise ValueError(
                f"{option}= belongs to a {owner!r} tile, not to a {kind!r} tile"
            )
    if (
        not isinstance(span, (tuple, list))
        or len(span) != 2
        or not all(isinstance(n, int) and n >= 1 for n in span)
    ):
        raise ValueError(
            f"span= is (columns, rows), two whole numbers of 1 or more; got {span!r}"
        )
    if tone is not None and tone not in _TONES:
        raise ValueError(f"unknown tone {tone!r}; tones: {', '.join(_TONES)}")
    if shape is not None and shape not in _ICON_SHAPES:
        raise ValueError(
            f"unknown icon shape {shape!r}; shapes: {', '.join(_ICON_SHAPES)}"
        )
    if values is not None and (
        len(values) < 2 or not all(isinstance(v, (int, float)) for v in values)
    ):
        raise ValueError(f"values= is a list of two numbers or more; got {values!r}")
    return _Tile(
        kind,
        (span[0], span[1]),
        tone,
        None if value is None else str(value),
        path,
        None if values is None else [float(v) for v in values],
        shape,
    )


def _pack_tiles(
    spans: list[tuple[int, int]], columns: int
) -> tuple[list[tuple[int, int]], int]:
    """Place each ``(columns, rows)`` span on a grid ``columns`` wide.

    Each tile takes the first free spot in reading order where it fits, so a
    small tile fills a hole an earlier large one left. Returns the
    ``(row, column)`` of each tile's top-left cell and the number of rows used.
    """
    occupied: list[list[bool]] = []
    placements: list[tuple[int, int]] = []

    def fits(row: int, col: int, width: int, height: int) -> bool:
        for r in range(row, row + height):
            if r < len(occupied) and any(occupied[r][col : col + width]):
                return False
        return True

    for width, height in spans:
        row = 0
        while True:
            col = next(
                (c for c in range(columns - width + 1) if fits(row, c, width, height)),
                None,
            )
            if col is not None:
                break
            row += 1
        while len(occupied) < row + height:
            occupied.append([False] * columns)
        for r in range(row, row + height):
            for c in range(col, col + width):
                occupied[r][c] = True
        placements.append((row, col))
    return placements, len(occupied)


def _plain_length(markdown: str) -> str:
    """Return the visible characters of an inline Markdown string."""
    without_props = re.sub(r"\]\[[^\]]*\]", "", markdown)
    return re.sub(r"[\[\]*_$`]", "", without_props)


def _wrapped_lines(words: list[str], chars_per_line: int) -> int:
    """Return the line count a greedy wrap of ``words`` takes."""
    lines, used = 1, 0
    for word in words:
        needed = len(word) if used == 0 else used + 1 + len(word)
        if needed > chars_per_line and used > 0:
            lines += 1
            used = len(word)
        else:
            used = needed
    return lines


def _fit_phrase(text: str, width: float, height: float) -> tuple[float, float]:
    """Return the largest fontsize (pt) and line gap (cm) at which ``text``
    fits a ``width`` x ``height`` box, from estimated glyph widths.
    """
    words = _plain_length(text).split()
    for size in (40, 34, 29, 25, 22, 19, 16.5, 14, 12, 10.5):
        em = size * CM_PER_PT
        chars_per_line = int(width / (0.6 * em))
        if chars_per_line < max(len(word) for word in words):
            continue
        lines = _wrapped_lines(words, chars_per_line)
        line_gap = 0.42 * em
        if lines * CAP_HEIGHT * em + (lines - 1) * line_gap <= height * 0.9:
            return size, line_gap
    return 10.5, 0.42 * 10.5 * CM_PER_PT


def _fit_number(value: str, width: float, height: float) -> float:
    """Return the fontsize (pt) at which ``value`` spans at most ``width`` and
    its capitals take at most 55% of ``height``.
    """
    em = min(height * 0.55 / CAP_HEIGHT, width / (GLYPH_ADVANCE * max(len(value), 1)))
    return min(em / CM_PER_PT, 110.0)


@contextmanager
def _scoped_config(values: dict[str, object]) -> Iterator[None]:
    """Set ``values`` for the duration of the block, then restore the old ones."""
    saved = {key: config.get(key) for key in values}
    config.set_multiple(values)
    try:
        yield
    finally:
        config.set_multiple(saved)


def _tone_fill(tone: str) -> str | Gradient:
    """Return the fill of a tone: a palette name or a two-stop gradient."""
    stops = _TONES[tone].fill
    if len(stops) == 1:
        return stops[0]
    return Gradient.linear(*stops, angle=60)


def _bullet_tile(size: float, color: str) -> Rectangle:
    return Rectangle(size, size, corner_radius=size * 0.3, fill_color=color)


def _lines(value: str | list[str]) -> list[str]:
    """Return a cover property as its lines: one per item of a list."""
    return [value] if isinstance(value, str) else list(value)


class PresentationTemplate(PresentationTemplateBase):
    fonts = ["Rubik"]
    directive_properties = {
        "section": "open a section slide: a numbered mosaic with the section title",
    }

    commands = {
        "tile": "a tile of a 'markdown bento' body",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#1e1d1b",
                "darkest_gray": "#2a2825",
                "darker_gray": "#3d3a35",
                "dark_gray": "#5e5a53",
                "gray": "#a9a39a",
                "lighter_gray": "#d9d4cb",
                "lightest_gray": "#e6e1d8",
                "white": "#fbfaf7",
                "red": "#cf5a34",
                "orange": "#e08a4e",
                "yellow": "#e2b65c",
                "green": "#3e7a5e",
                "aqua": "#4f9a93",
                "blue": "#4d7593",
                "purple": "#8a6a8f",
                "bento.page": "#ebe6dd",
                "bento.paper": "#fbfaf7",
                "bento.ink": "#1e1d1b",
                "bento.ink_soft": "#6e6a63",
                "bento.clay": "#cf5a34",
                "bento.clay_soft": "#f0a27e",
                "bento.pine": "#1f4d45",
                "bento.sage": "#c6d3b6",
                "bento.apricot": "#f4d2a2",
                "bento.mist": "#c8d8e2",
            }
        )

        font = "Rubik"
        config.set_multiple(
            {
                "bento.margin": 0.3,
                "bento.gutter": 0.18,
                "bento.corner_radius": 0.3,
                "bento.image_corner_radius": 0.22,
                "bento.padding": 0.4,
                "bento.header_height": 1.55,
                "bento.columns": 4,
                "bento.tile_fontsize": 9.5,
                "text.font": font,
                "text.fontsize": 11.0,
                "text.color": "bento.ink",
                "region.content.arrange_gap": 0.3,
                "title.font": font,
                "title.fontweight": 700,
                "title.fontsize": 17.0,
                "title.color": "bento.ink",
                "subtitle.font": font,
                "subtitle.fontsize": 9.5,
                "subtitle.color": "bento.ink_soft",
                "h3.font": font,
                "h3.fontweight": 700,
                "h3.fontsize": 12.5,
                "h3.color": "bento.ink",
                "h4.font": font,
                "h4.fontweight": 700,
                "h4.fontsize": 11.0,
                "h4.color": "bento.ink",
                "h5.font": font,
                "h5.fontweight": 500,
                "h5.fontsize": 10.0,
                "h5.color": "bento.ink_soft",
                "h6.font": font,
                "h6.fontweight": 500,
                "h6.fontsize": 9.0,
                "h6.color": "bento.ink_soft",
                "math.color": "bento.ink",
                "cover.title.font": font,
                "cover.title.fontweight": 800,
                "cover.title.fontsize": 38.0,
                "cover.title.color": "bento.ink",
                "cover.subtitle.font": font,
                "cover.subtitle.fontweight": 500,
                "cover.subtitle.fontsize": 15.0,
                "cover.subtitle.color": "bento.paper",
                "cover.author.font": font,
                "cover.author.fontweight": 700,
                "cover.author.fontsize": 11.0,
                "cover.author.color": "bento.ink",
                "footer.font": font,
                "footer.fontweight": 800,
                "footer.fontsize": 17.0,
                "footer.color": "bento.paper",
                "table.fontsize": 10.0,
                "table.header_fontweight": 700,
                "table.header_color": "bento.paper",
                "table.header_bg_color": "bento.pine",
                "table.bg_color": "bento.page",
                "table.rules": "rows",
                "table.rule_color": "bento.paper",
                "table.outer_rule_width": 0.001,
                "table.inner_rule_width": 0.045,
                "table.padding_x": 0.35,
                "table.padding_y": 0.2,
                "table.corner_radius": 0.22,
                "list.bullet.symbols": ["tile", "dash", "circle_outline"],
                "list.bullet.gap": 0.22,
            }
        )
        self.bullet_symbols["tile"] = _bullet_tile

        self._section_number = 0
        self._slide_holds_bento = False
        self._caption_pills: list[tuple[Rectangle, Region]] = []

    # --- Geometry -----------------------------------------------------------
    def _page_frame(self) -> tuple[float, float, float, float]:
        """Return the ``(left, top, right, bottom)`` of the page inside its margin."""
        W, H = config.slide_width, config.slide_height
        margin = config.get("bento.margin")
        return (-W / 2 + margin, H / 2 - margin, W / 2 - margin, -H / 2 + margin)

    def _header_frames(self) -> tuple[tuple[float, ...], tuple[float, ...]]:
        """Return the frames of the title tile and of the number tile."""
        left, top, right, _ = self._page_frame()
        header = config.get("bento.header_height")
        number_left = right - header
        title_tile = (left, top, number_left - config.get("bento.gutter"), top - header)
        number_tile = (number_left, top, right, top - header)
        return title_tile, number_tile

    def _body_frame(self, has_header: bool) -> tuple[float, float, float, float]:
        """Return the frame of the body tile: under the header row, or the
        whole page inside its margin.
        """
        left, top, right, bottom = self._page_frame()
        if has_header:
            top -= config.get("bento.header_height") + config.get("bento.gutter")
        return (left, top, right, bottom)

    def _slide_has_header(self) -> bool:
        slide = self.current_slide
        return not slide.is_cover and (bool(slide.title) or slide.subtitle is not None)

    @staticmethod
    def _set_frame(
        region: Region, frame: tuple[float, ...], inset: float = 0.0
    ) -> Region:
        """Give ``region`` the box ``frame`` shrunk by ``inset``."""
        left, top, right, bottom = frame
        return (
            region.set_center(((left + right) / 2, (top + bottom) / 2))
            .set_width(right - left - 2 * inset)
            .set_height(top - bottom - 2 * inset)
        )

    @staticmethod
    def _region_frame(region: Region) -> tuple[float, float, float, float]:
        cx, cy = region.center
        return (
            cx - region.width / 2,
            cy + region.height / 2,
            cx + region.width / 2,
            cy - region.height / 2,
        )

    @staticmethod
    def _tile_rect(
        frame: tuple[float, ...], tone: str, z_order: float | None = None
    ) -> Rectangle:
        """Return the rounded fill of a tile covering ``frame`` in ``tone``."""
        left, top, right, bottom = frame
        return Rectangle(
            right - left,
            top - bottom,
            corner_radius=config.get("bento.corner_radius"),
            fill_color=_tone_fill(tone),
            pos=(left, top),
            anchor="top-left",
            z_order=z_order,
        )

    def setup_layout(self) -> None:
        title_tile, number_tile = self._header_frames()
        inset = config.get("bento.padding") + 0.1
        title_region = self._set_frame(self.layout.get("title"), title_tile, inset)
        title_region.set_height(config.get("bento.header_height") - 0.24)
        title_region.set_anchor_default("center-left").set_arrange_gap(0.24)
        self._set_frame(self.layout.get("footer"), number_tile)
        self.layout.get("footer").set_anchor_default("center")

    # --- Slide lifecycle ----------------------------------------------------
    def on_slide_start(self) -> None:
        """Lay the body out under the header row and forget the last slide's
        tiles.
        """
        self._slide_holds_bento = False
        self._caption_pills = []
        self._set_frame(
            self.layout.get("content"),
            self._body_frame(True),
            config.get("bento.padding") + 0.1,
        )

    def background(self) -> Group:
        """Return the page, with the header row and the body tile the slide
        carries.
        """
        if self.current_slide.is_cover:
            return self._backdrop(False, False)
        return self._backdrop(self._slide_has_header(), not self._slide_holds_bento)

    @functools.cache
    def _backdrop(self, has_header: bool, has_body_tile: bool) -> Group:
        """Return the warm page with the header tiles and the paper body tile."""
        W, H = config.slide_width, config.slide_height
        group = Group(children=[Rectangle(W, H, fill_color="bento.page")])
        if has_header:
            title_tile, number_tile = self._header_frames()
            group.add(self._tile_rect(title_tile, "paper"))
            group.add(self._tile_rect(number_tile, "clay"))
        if has_body_tile:
            group.add(self._tile_rect(self._body_frame(has_header), "paper"))
        return group

    def on_slide_arranged(self) -> None:
        """Fit each caption pill of an image tile around its arranged caption."""
        for pill, region in self._caption_pills:
            if not region.elements:
                pill.set_hidden(True)
                continue
            x, y, w, h = union_bbox(region.elements)
            inset = 0.16
            pill.set_width(w + 2 * inset)
            pill.set_height(h + 2 * inset)
            pill.move_to((x, y))

    def add_title(self) -> Group:
        """Build the title and the subtitle, stacked in the title tile.

        A slide with an empty ``#`` heading and no subtitle has no header row:
        its body takes the whole page.
        """
        slide = self.current_slide
        title_region = self.layout.get("title")
        members = Group()
        if not self._slide_has_header():
            self._set_frame(
                self.layout.get("content"),
                self._body_frame(False),
                config.get("bento.padding") + 0.1,
            )
        for text, role in ((slide.title, "title"), (slide.subtitle, "subtitle")):
            if not text:
                continue
            el = Text(
                text,
                font=config.get(f"{role}.font"),
                fontsize=config.get(f"{role}.fontsize"),
                weight=config.get(f"{role}.fontweight"),
                fill_color=config.get(f"{role}.color"),
                letter_spacing=-0.01 if role == "title" else None,
                line_gap=0.22,
                max_width=config.get(f"{role}.max_width") or title_region.width,
            )
            title_region.add(el)
            members.add(el)
        slide.add(members)
        return members

    def add_footer(self, show_total: bool = False) -> Group:
        """Build the page number, set in the number tile of the header row.

        A slide with no header row carries no number.
        """
        slide = self.current_slide
        members = Group()
        if not self._slide_has_header():
            return members
        if show_total and self.total_slides is None:
            raise ValueError(
                "add_footer(show_total=True) needs a declared total in the presentation"
            )
        label = (
            f"{slide.number}/{self.total_slides}" if show_total else str(slide.number)
        )
        members.add(
            Text(
                label,
                font=config.get("footer.font"),
                fontsize=config.get("footer.fontsize") * min(1.0, 2.5 / len(label)),
                weight=config.get("footer.fontweight"),
                fill_color=config.get("footer.color"),
                letter_spacing=-0.03,
                pos=self.layout.get("footer").center,
                anchor="center",
            )
        )
        return members

    # --- Content ------------------------------------------------------------
    def add_image(self, path: str, region: str = "active", **image_kwargs) -> Image:
        """Add an image as the base does, its corners rounded to
        ``bento.image_corner_radius`` unless ``corner_radius`` is given.
        """
        image_kwargs.setdefault(
            "corner_radius", config.get("bento.image_corner_radius")
        )
        return super().add_image(path, region, **image_kwargs)

    # --- Tiles --------------------------------------------------------------
    def tile(self, *args, **kwargs) -> None:
        """Raise: ``> tile`` opens a tile inside a ``markdown bento`` body only."""
        raise ValueError(
            "'> tile' is only valid inside a 'markdown bento' block, where it "
            "opens a tile"
        )

    def add_bento(self, blocks: list[Block], args: str) -> None:
        """Render a ``markdown bento`` body as a mosaic of tiles.

        ``> tile : <kind>, span=(columns, rows), tone=..., ...`` lines split the
        body; the blocks after each line (a blank line after it) are that
        tile's content. The tiles are packed in reading order onto a grid
        ``columns`` wide (``args`` may carry ``columns=``, ``bento.columns`` by
        default), each at the first free spot it fits, and the rows share the
        height of the body tile, which the mosaic replaces. The kinds:

        - ``"text"``: the content, set at ``bento.tile_fontsize`` from the top.
        - ``"phrase"``: the content set large, sized to the tile, at its foot.
        - ``"number"``: ``value=`` set huge at the top, the content as its label.
        - ``"image"``: ``path=`` filling the tile, the content on a caption pill.
        - ``"chart"``: ``values=`` as bars along the foot, the content above.
        - ``"icon"``: ``shape=`` (one of ``ring``, ``arrow``, ``plus``,
          ``spark``, ``dots``) in the top corner, the content as its label.

        ``tone`` is one of the template's tones (``paper``, ``sage``,
        ``apricot``, ``mist``, ``clay``, ``pine``, ``ink``, ``dawn``,
        ``tide``); a tile naming none takes the next one of a fixed cycle. A
        ``> pause`` in the body reveals the tiles after it on a later step.
        Each tile's content lands in a region named ``bento-<n>``, counted
        from 1 in the order of the ``> tile`` lines.
        """
        props = eval_props(args)
        columns = props.pop("columns", config.get("bento.columns"))
        if props:
            raise ValueError(
                f"bento: unknown option {', '.join(map(repr, props))}; "
                "the only option is columns"
            )

        tiles: list[tuple[_Tile, list[Block]]] = []
        for block in blocks:
            if isinstance(block, MethodCall) and block.name == "tile":
                try:
                    spec = eval_call(block.args, _tile_spec)
                    if spec.span[0] > columns:
                        raise ValueError(
                            f"span {spec.span} is wider than the {columns} "
                            "columns of the bento"
                        )
                except (TypeError, ValueError) as exc:
                    error = ValueError(f"'> tile': {exc}")
                    error.deck_line = block.line
                    raise error from None
                tiles.append((spec, []))
            elif not tiles:
                error = ValueError(
                    "bento: content before the first '> tile' line; every block "
                    "of a bento body belongs to the tile opened above it"
                )
                error.deck_line = block.line
                raise error
            else:
                tiles[-1][1].append(block)
        if not tiles:
            raise ValueError("bento: the body holds no '> tile' line")

        placements, rows = _pack_tiles([spec.span for spec, _ in tiles], columns)
        template = [[f"hole-{r}-{c}" for c in range(columns)] for r in range(rows)]
        for index, ((spec, _), (row, col)) in enumerate(zip(tiles, placements)):
            for r in range(row, row + spec.span[1]):
                for c in range(col, col + spec.span[0]):
                    template[r][c] = f"tile-{index}"
        gutter = config.get("bento.gutter")
        left, top, right, bottom = self._body_frame(self._slide_has_header())
        cells = Region.from_vertices((left, top), (right, bottom)).grid(
            template, hgap=gutter, vgap=gutter
        )
        self._slide_holds_bento = True

        phrases: list[Region] = []
        bodies: list[Region] = []
        for index, (spec, body) in enumerate(tiles):
            tone = spec.tone or _TONE_CYCLE[index % len(_TONE_CYCLE)]
            region = self._add_tile(
                spec, tone, cells[f"tile-{index}"], body, f"bento-{index + 1}"
            )
            bodies.append(region)
            if spec.kind == "phrase":
                phrases.append(region)

        measure_all(el for region in bodies for el in region.elements)
        for region in phrases:
            texts = [el for el in region.elements if isinstance(el, Text)]
            gaps = region.arrange_gap * (len(region.elements) - 1)
            self.fit_text_height(texts, region.height - gaps, 0.5)

    def _add_tile(
        self, spec: _Tile, tone: str, cell: Region, body: list[Block], name: str
    ) -> Region:
        """Draw one tile in ``cell`` and render its ``body`` into the layout
        region ``name``, which this returns.
        """
        slide = self.current_slide
        padding = config.get("bento.padding")
        left, top, right, bottom = self._region_frame(cell)
        inner_w = cell.width - 2 * padding
        inner_h = cell.height - 2 * padding
        colors = _TONES[tone]

        if spec.kind == "image":
            slide.add(
                Image(
                    spec.path,
                    width=cell.width,
                    height=cell.height,
                    corner_radius=config.get("bento.corner_radius"),
                    pos=(left, top),
                    anchor="top-left",
                    z_order=TILE_Z,
                )
            )
        else:
            slide.add(self._tile_rect((left, top, right, bottom), tone, TILE_Z))

        anchor = "top-left" if spec.kind in ("text", "chart") else "bottom-left"
        body_region = Region(
            cell.center, inner_w, inner_h, anchor=anchor, arrange_gap=0.16
        )
        text_color = colors.text
        fontsize = config.get("bento.tile_fontsize")
        weight = config.get("text.fontweight")
        line_gap = 0.12

        if spec.kind == "number":
            slide.add(
                Text(
                    spec.value,
                    font=config.get("cover.title.font"),
                    fontsize=_fit_number(spec.value, inner_w, inner_h),
                    weight=800,
                    letter_spacing=-0.03,
                    fill_color=colors.accent,
                    pos=(left + padding, top - padding),
                    anchor="top-left",
                )
            )
        elif spec.kind == "phrase":
            text = " ".join(
                inlines_to_markdown(block.inlines)
                for block in body
                if isinstance(block, Paragraph)
            )
            fontsize, line_gap = _fit_phrase(text or "x", inner_w, inner_h)
            body_region.set_arrange_gap(line_gap)
            weight = 700
        elif spec.kind == "image":
            text_color = "bento.ink"
            if body:
                pill = Rectangle(
                    1.0,
                    1.0,
                    corner_radius=0.2,
                    fill_color="bento.paper",
                    z_order=TILE_DECORATION_Z,
                )
                slide.add(pill)
                self._caption_pills.append((pill, body_region))
        elif spec.kind == "chart":
            for bar in self._chart_bars(
                spec.values,
                colors,
                left + padding,
                bottom + padding,
                inner_w,
                inner_h * 0.58,
            ):
                slide.add(bar)
        elif spec.kind == "icon":
            size = min(inner_h * 0.5, inner_w * 0.36, 1.6)
            slide.add(
                self._icon(
                    spec.shape, colors, (right - padding - size, top - padding), size
                )
            )
            if inner_h < 2.5:
                label_width = inner_w - size - 0.25
                body_region.set_width(label_width)
                body_region.set_center(
                    (left + padding + label_width / 2, cell.center.y)
                )

        self.layout.add(name, body_region)
        with _scoped_config(
            {
                "text.fontsize": fontsize,
                "text.fontweight": weight,
                "text.line_gap": line_gap,
                "text.color": text_color,
                "h3.color": text_color,
                "h4.color": text_color,
                "h5.color": text_color,
                "h6.color": text_color,
                "math.color": text_color,
                "math.fontsize": fontsize,
            }
        ):
            self.add_fragment(body, f"region={name!r}")
        return body_region

    @staticmethod
    def _chart_bars(
        values: list[float],
        colors: _Tone,
        left: float,
        bottom: float,
        width: float,
        height: float,
    ) -> list[Rectangle]:
        """Return one rounded bar per value along the foot of a tile, the last
        one in full accent and the others tinted with it.
        """
        count = len(values)
        bar_w = width / (count + (count - 1) * 0.35)
        step = bar_w * 1.35
        top_value = max(values)
        bars = []
        for i, value in enumerate(values):
            last = i == count - 1
            bars.append(
                Rectangle(
                    bar_w,
                    max(height * value / top_value, bar_w),
                    corner_radius=min(bar_w / 2, 0.14),
                    fill_color=colors.accent,
                    fill_opacity=1.0 if last else 0.3,
                    pos=(left + i * step, bottom),
                    anchor="bottom-left",
                    z_order=TILE_DECORATION_Z,
                )
            )
        return bars

    @staticmethod
    def _icon(
        shape: str, colors: _Tone, top_left: tuple[float, float], size: float
    ) -> Group:
        """Return an icon of ``size`` cm with its top-left corner at ``top_left``."""
        x0, y0 = top_left
        cx, cy = x0 + size / 2, y0 - size / 2
        r = size / 2
        accent, ink = colors.accent, colors.text
        z = TILE_DECORATION_Z
        pieces: list[Element]
        match shape:
            case "ring":
                stroke = size * 0.11
                pieces = [
                    Circle(
                        r - stroke / 2,
                        pos=(cx, cy),
                        fill_opacity=0,
                        stroke_color=ink,
                        stroke_width=stroke,
                        stroke_opacity=0.18,
                        z_order=z,
                    ),
                    Arc(
                        r - stroke / 2,
                        90,
                        -270,
                        circle_center=(cx, cy),
                        stroke_color=accent,
                        stroke_width=stroke,
                        stroke_cap="round",
                        z_order=z,
                    ),
                    Circle(r * 0.22, pos=(cx, cy), fill_color=accent, z_order=z),
                ]
            case "arrow":
                t = size * 0.17  # shaft thickness
                head = size * 0.5
                local = [
                    (-r, -t / 2),
                    (r - head, -t / 2),
                    (r - head, -head * 0.62),
                    (r, 0.0),
                    (r - head, head * 0.62),
                    (r - head, t / 2),
                    (-r, t / 2),
                ]
                cos45 = math.sqrt(0.5)
                points = [
                    (cx + 0.92 * (px - py) * cos45, cy + 0.92 * (px + py) * cos45)
                    for px, py in local
                ]
                pieces = [
                    Circle(
                        r, pos=(cx, cy), fill_color=ink, fill_opacity=0.1, z_order=z
                    ),
                    Polygon(points, fill_color=accent, z_order=z),
                ]
            case "plus":
                t = size * 0.26
                pieces = [
                    Rectangle(
                        size,
                        t,
                        corner_radius=t / 2,
                        pos=(cx, cy),
                        fill_color=accent,
                        z_order=z,
                    ),
                    Rectangle(
                        t,
                        size,
                        corner_radius=t / 2,
                        pos=(cx, cy),
                        fill_color=accent,
                        z_order=z,
                    ),
                ]
            case "spark":
                inner = r * 0.22
                points = []
                for k in range(8):
                    angle = math.pi / 2 + k * math.pi / 4
                    radius = r if k % 2 == 0 else inner
                    points.append(
                        (cx + radius * math.cos(angle), cy + radius * math.sin(angle))
                    )
                pieces = [Polygon(points, fill_color=accent, z_order=z)]
            case "dots":
                dot = size / 7
                pieces = [
                    Circle(
                        dot,
                        pos=(
                            x0 + dot + i * (size - 2 * dot) / 2,
                            y0 - dot - j * (size - 2 * dot) / 2,
                        ),
                        fill_color=accent if (i, j) == (2, 2) else ink,
                        fill_opacity=1.0 if (i, j) == (2, 2) else 0.22,
                        z_order=z,
                    )
                    for i in range(3)
                    for j in range(3)
                ]
        return Group(children=pieces)

    # --- Covers and dividers ------------------------------------------------
    def _mosaic(
        self, template: list[list[str]], height_ratios: list[float] | None = None
    ) -> dict[str, Region]:
        """Split the page into the tiles of ``template``."""
        left, top, right, bottom = self._page_frame()
        frame = Region.from_vertices((left, top), (right, bottom))
        gutter = config.get("bento.gutter")
        return frame.grid(
            template, hgap=gutter, vgap=gutter, height_ratios=height_ratios
        )

    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover mosaic: a large title tile, the subtitle on a pine
        tile, the authors (one line each) and the date on tiles of their own,
        the logos on a paper tile, and tone tiles carrying icons.
        """
        tiles = self._mosaic(
            [
                ["title", "title", "title", "title", "ring", "spark"],
                ["title", "title", "title", "title", "lead", "lead"],
                ["title", "title", "title", "title", "lead", "lead"],
                ["author", "author", "date", "glow", "corner", "corner"],
            ],
            height_ratios=[1, 1, 1, 0.9],
        )
        padding = config.get("bento.padding")
        logos = props.get("logos")
        members = Group()
        tones = {
            "title": "paper",
            "ring": "clay",
            "spark": "apricot",
            "lead": "pine",
            "author": "sage",
            "date": "mist",
            "glow": "dawn",
            "corner": "paper" if logos is not None else "ink",
        }
        for name, tone in tones.items():
            members.add(self._tile_rect(self._region_frame(tiles[name]), tone, TILE_Z))

        def inner(name: str) -> Region:
            region = tiles[name]
            return Region(
                region.center, region.width - 2 * padding, region.height - 2 * padding
            )

        def stacked_lines(lines: list[str], role: str, name: str, **style) -> None:
            style = {
                "font": config.get(f"{role}.font"),
                "fontsize": config.get(f"{role}.fontsize"),
                "weight": config.get(f"{role}.fontweight"),
                "fill_color": config.get(f"{role}.color"),
                "max_width": inner(name).width,
                **style,
            }
            texts = [Text(line, **style) for line in lines]
            self.fit_text_height(texts, inner(name).height - 0.12 * (len(texts) - 1))
            arrange(
                texts,
                inner(name).get_anchor_point("bottom-left"),
                "bottom-left",
                gap=0.12,
            )
            for text in texts:
                members.add(text)

        stacked_lines(
            [title], "cover.title", "title", letter_spacing=-0.02, line_gap=0.3
        )
        subtitle = props.get("subtitle")
        if subtitle:
            stacked_lines(_lines(subtitle), "cover.subtitle", "lead", line_gap=0.18)
        else:
            members.add(
                self._icon(
                    "arrow",
                    _TONES["pine"],
                    inner("lead").get_anchor_point("top-left"),
                    1.4,
                )
            )
        if props.get("author"):
            stacked_lines(_lines(props["author"]), "cover.author", "author")
        if props.get("date"):
            stacked_lines(
                [", ".join(_lines(props["date"]))], "cover.author", "date", weight=500
            )
        for name, shape in (("ring", "ring"), ("spark", "spark")):
            members.add(
                self._icon(
                    shape,
                    _TONES[tones[name]],
                    inner(name).get_anchor_point("top-left"),
                    min(inner(name).height, 1.2),
                )
            )
        if logos is not None:
            for logo in self.cover_logos(logos, tiles["corner"]):
                members.add(logo)
        else:
            members.add(
                self._icon(
                    "dots",
                    _TONES["ink"],
                    inner("corner").get_anchor_point("top-left"),
                    inner("corner").height,
                )
            )

        self.current_slide.add(members)
        return members

    def on_directive(self, directive: Directive) -> None:
        """Open a section divider on ``section:``, then run the base directive
        handling.
        """
        section = directive.get("section")
        if section is not None:
            self._section_number += 1
            self.new_slide(is_cover=True)
            self._add_section_divider(str(section), self._section_number)
            self.end_slide()
        super().on_directive(directive)

    def _add_section_divider(self, title: str, number: int) -> Group:
        """Build a section divider: the section number huge on a clay tile, the
        title on a paper tile under a ``SECTION`` eyebrow, and tone tiles
        around them.
        """
        tiles = self._mosaic(
            [
                ["sage", "ring", "title", "title", "title", "title"],
                ["glow", "glow", "title", "title", "title", "title"],
                ["number", "number", "title", "title", "title", "title"],
                ["number", "number", "title", "title", "title", "title"],
            ]
        )
        padding = config.get("bento.padding")
        members = Group()
        for name, tone in {
            "sage": "sage",
            "ring": "pine",
            "glow": "dawn",
            "number": "clay",
            "title": "paper",
        }.items():
            members.add(self._tile_rect(self._region_frame(tiles[name]), tone, TILE_Z))

        number_tile = tiles["number"]
        number_left, number_top, _, _ = self._region_frame(number_tile)
        label = f"{number:02d}"
        members.add(
            Text(
                label,
                font=config.get("cover.title.font"),
                fontsize=_fit_number(
                    label, number_tile.width - 2 * padding, number_tile.height * 1.5
                ),
                weight=800,
                letter_spacing=-0.03,
                fill_color="bento.paper",
                pos=(number_left + padding, number_top - padding),
                anchor="top-left",
            )
        )
        title_tile = tiles["title"]
        title_left, title_top, _, title_bottom = self._region_frame(title_tile)
        members.add(
            Text(
                "SECTION",
                font=config.get("cover.title.font"),
                fontsize=8,
                weight=700,
                letter_spacing=0.18,
                fill_color="bento.ink_soft",
                pos=(title_left + padding, title_top - padding),
                anchor="top-left",
            )
        )
        title_el = Text(
            title,
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            letter_spacing=-0.02,
            line_gap=0.3,
            max_width=title_tile.width - 2 * padding,
            pos=(title_left + padding, title_bottom + padding),
            anchor="bottom-left",
        )
        self.fit_text_height([title_el], title_tile.height - 2 * padding - 0.7)
        members.add(title_el)
        ring = tiles["ring"]
        ring_left, ring_top, _, _ = self._region_frame(ring)
        members.add(
            self._icon(
                "ring",
                _TONES["pine"],
                (ring_left + padding, ring_top - padding),
                min(ring.width, ring.height) - 2 * padding,
            )
        )
        self.current_slide.add(members)
        return members
