"""Dunes template: Sand and dark brown, with dunes made of dots.

Light slides sit on pale sand and dark slides on deep umber. Headlines are a
light grotesque set top-left, labels and body text are monospace, and content
sits at the bottom of the page. The cover, the section slides and the
``dune panel`` command carry a halftone dune: a shaded heightfield of dune
ridges printed as dots of varying size, rasterised once per drawing into
``.mate_cache/dunes/``.
Colours: full palette + ``dunes.*``. Re-tint the tones through
``light_paper``, ``light_raised``, ``light_muted``, ``dark_paper``,
``dark_raised``, ``dark_muted`` and the dune through ``dot``, ``dot_deep``,
``dot_pale``. ``paper``, ``ink``, ``muted``, ``raised`` and ``accent`` take
the hex of the current slide's tone when each slide opens; content and config
keys name those.
Directives: ``tone`` (``light`` or ``dark``) sets the tone of every later
slide; ``section`` opens an uncounted section slide in the other tone and sets
the running section of the footer.
Commands: ``> tone : "dark"`` (first line of a slide) sets the tone of that
slide alone; ``> metrics : [(value, label), ...]`` stacks metric cards down
the right side; ``> dune panel`` fills the right side with a dune.
Fences: ``markdown steps`` draws one numbered column per ``###`` heading.
Fonts: Host Grotesk for headlines and figures, Fragment Mono for the rest.
Footer: the deck title, the running section and the page number.
Defines: ``background``, ``on_slide_start``, ``add_cover``, ``add_title``,
``add_footer``, ``add_heading``, ``add_paragraph``, ``add_bullet_item``.
"""

from __future__ import annotations

import functools
import hashlib
import os
import struct
import zlib

import numpy as np

from ..cache import CACHE_DIR
from ..composition.arrange import arrange
from ..composition.layout import Region
from ..config import config
from ..core.authoring import eval_props
from ..core.directive import Directive
from ..core.element import Element
from ..core.template import PresentationTemplateBase
from ..elements.group import Group
from ..elements.image import Image
from ..elements.shapes import Line, Polygon, Rectangle
from ..elements.spacing import VSpace
from ..elements.text import Text
from ..parser import BulletList, Heading, OrderedList, Paragraph, inlines_to_markdown

# Ordered-dither thresholds that pick the colour of each dot between two tiers.
_BAYER4 = (
    np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + 0.5
) / 16

_CM_PER_PT = 2.54 / 72
_CAP_HEIGHT = 0.7  # cap height of both bundled families, in em
_DUNE_CELL = 0.13  # pitch of the dot grid, in cm
_DUNE_PIXELS_PER_CM = 120


def _cap(fontsize: float) -> float:
    """Return the cap height in cm of a line set at ``fontsize`` points."""
    return _CAP_HEIGHT * fontsize * _CM_PER_PT


def _hex_rgb(color: str) -> tuple[int, int, int]:
    return tuple(int(color[i : i + 2], 16) for i in (1, 3, 5))


def _png_bytes(indices: np.ndarray, palette: list[tuple[int, int, int, int]]) -> bytes:
    """Encode an ``(h, w)`` uint8 array of indices into ``palette``, a list of
    RGBA entries, as an indexed PNG file.
    """
    height, width = indices.shape

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    rows = np.concatenate([np.zeros((height, 1), np.uint8), indices], 1)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0))
        + chunk(b"PLTE", bytes(v for r, g, b, _ in palette for v in (r, g, b)))
        + chunk(b"tRNS", bytes(a for *_, a in palette))
        + chunk(b"IDAT", zlib.compress(rows.tobytes()))
        + chunk(b"IEND", b"")
    )


def _dune_png(width, height, crest, colors, seed):
    """Return the path of a PNG of a halftone dune field.

    The field is a heightfield of asymmetric dune ridges lit from the upper
    left; each cell of a square grid carries a dot whose area follows the
    shade there. ``crest(X)`` is the height of the silhouette above which the
    field fades out, in cm from the drawing's centre. ``colors`` holds the hex
    of the dots in shade and of the darkest dots. The page shows through
    between the dots. The file is named after a hash of the dots and written
    when missing.
    """
    cell = _DUNE_CELL
    nx, ny = int(round(width / cell)), int(round(height / cell))
    X, Y = np.meshgrid(
        (np.arange(nx) + 0.5) * width / nx - width / 2,
        height / 2 - (np.arange(ny) + 0.5) * height / ny,
    )
    rng = np.random.default_rng(seed)

    warp = 0.55 * np.sin(X * 0.42 + 0.8 + seed) + 0.25 * np.sin(X * 1.05 - Y * 0.3 + 2)
    phase = (Y * 0.9 - X * 0.35 + warp) / 1.5
    frac = phase - np.floor(phase)
    ridge = np.where(frac < 0.78, frac / 0.78, (1 - frac) / 0.22)
    ridge = ridge * (0.8 + 0.2 * np.sin(X * 0.3))
    slope_y, slope_x = np.gradient(ridge, cell)
    normal = np.stack([-slope_x * 0.18, slope_y * 0.18, np.ones_like(ridge)])
    normal /= np.linalg.norm(normal, axis=0)
    lambert = np.tensordot(np.array([-0.6, 0.55, 0.58]), normal, axes=1)
    shade = np.clip((1 - lambert - 0.12) * 1.9, 0, 1)

    envelope = np.clip((crest(X) - Y) / 0.9, 0, 1) ** 0.7
    intensity = shade * envelope
    noise = rng.normal(0, 0.05, X.shape) * (intensity > 0.05)
    intensity = np.clip(intensity + noise, 0, 1)

    radius = cell * 0.52 * np.sqrt(intensity)
    radius[radius <= cell * 0.09] = 0.0
    threshold = np.tile(_BAYER4, (ny // 4 + 1, nx // 4 + 1))[:ny, :nx]
    deep = (radius > 0) & (intensity > 0.6 + 0.35 * threshold)

    key = hashlib.sha256(
        np.round(radius, 4).tobytes() + deep.tobytes() + repr(colors).encode()
    ).hexdigest()[:16]
    path = CACHE_DIR / "dunes" / f"{key}.png"
    if path.exists():
        return path

    # Every pixel lies in one cell of the grid: its dot's coverage is the
    # distance from the cell centre against the dot's radius, antialiased
    # over one pixel.
    pixels_x = int(round(width * _DUNE_PIXELS_PER_CM))
    pixels_y = int(round(height * _DUNE_PIXELS_PER_CM))
    px = (np.arange(pixels_x) + 0.5) / pixels_x * nx
    py = (np.arange(pixels_y) + 0.5) / pixels_y * ny
    column, row = px.astype(int), py.astype(int)
    dx = (px - column - 0.5) * (width / nx)
    dy = (py - row - 0.5) * (height / ny)
    distance = np.hypot(dx[None, :], dy[:, None])
    cell_radius = radius[row[:, None], column[None, :]]
    alpha = np.clip((cell_radius - distance) * _DUNE_PIXELS_PER_CM + 0.5, 0, 1)
    alpha[cell_radius == 0] = 0

    # One palette entry per dot colour and per sixteenth of coverage.
    levels = 16
    tier = deep[row[:, None], column[None, :]].astype(np.uint8)
    indices = tier * levels + np.round(alpha * (levels - 1)).astype(np.uint8)
    palette = [
        (*_hex_rgb(color), round(255 * level / (levels - 1)))
        for color in colors
        for level in range(levels)
    ]

    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(f".{os.getpid()}.partial.png")
    partial.write_bytes(_png_bytes(indices, palette))
    partial.replace(path)
    return path


class PresentationTemplate(PresentationTemplateBase):
    margin = 0.45  # slide edge to every block
    text_measure = 9.2  # widest line of a paragraph or bullet, in cm
    side_column_width = 5.8  # width of the metric cards
    panel_width = 6.7  # width of the dune panel
    side_column_gap = 0.6
    steps_height = 4.6  # default height of a ``markdown steps`` block
    fonts = ["Fragment Mono", "Host Grotesk"]
    directive_properties = {
        "tone": "the tone of every later slide, 'light' or 'dark'",
        "section": "open a section slide and set the running section of the footer",
    }

    commands = {
        "tone": "the tone of this slide: light or dark",
        "metrics": "metric cards stacked down the right side of the page",
        "dune_panel": "a panel of halftone dune on the right side of the page",
    }

    def setup(self) -> None:
        config.colors.set_multiple(
            {
                "black": "#2a1912",
                "darkest_gray": "#35241b",
                "darker_gray": "#4a372c",
                "dark_gray": "#6b5647",
                "gray": "#b09c8b",
                "lighter_gray": "#dccdbb",
                "lightest_gray": "#e9ddcd",
                "white": "#f7f0e6",
                "dunes.light_paper": "#f1e7d9",
                "dunes.light_raised": "#e6d5bf",
                "dunes.light_muted": "#86705f",
                "dunes.dark_paper": "#2a1912",
                "dunes.dark_raised": "#3b271d",
                "dunes.dark_muted": "#a8907e",
                "dunes.dot": "#c9774b",
                "dunes.dot_deep": "#93401f",
                "dunes.dot_pale": "#ebbf98",
                "dunes.paper": "#f1e7d9",
                "dunes.ink": "#2a1912",
                "dunes.muted": "#86705f",
                "dunes.raised": "#e6d5bf",
                "dunes.accent": "#93401f",
            }
        )

        mono, grotesque = "Fragment Mono", "Host Grotesk"
        config.set_multiple(
            {
                "region.content.anchor": "bottom-left",
                "region.content.arrange_gap": 0.3,
                "text.font": mono,
                "text.fontsize": 8.0,
                "text.color": "dunes.ink",
                "text.line_gap": 0.13,
                "title.font": grotesque,
                "title.fontweight": 300,
                "title.fontsize": 26.0,
                "title.color": "dunes.ink",
                "title.max_width": 8.0,
                "subtitle.font": mono,
                "subtitle.fontsize": 7.0,
                "subtitle.color": "dunes.muted",
                "subtitle.max_width": 8.0,
                "h3.font": mono,
                "h3.fontweight": "regular",
                "h3.fontsize": 8.0,
                "h3.color": "dunes.ink",
                "h4.font": mono,
                "h4.fontweight": "regular",
                "h4.fontsize": 7.5,
                "h4.color": "dunes.ink",
                "h5.font": mono,
                "h5.fontweight": "regular",
                "h5.fontsize": 7.0,
                "h5.color": "dunes.muted",
                "h6.font": mono,
                "h6.fontweight": "regular",
                "h6.fontsize": 7.0,
                "h6.color": "dunes.muted",
                "cover.title.font": grotesque,
                "cover.title.fontweight": 300,
                "cover.title.fontsize": 50.0,
                "cover.title.color": "dunes.ink",
                "cover.subtitle.font": mono,
                "cover.subtitle.fontsize": 7.5,
                "cover.subtitle.color": "dunes.ink",
                "cover.author.font": mono,
                "cover.author.fontsize": 6.0,
                "cover.author.color": "dunes.muted",
                "cover.logos.anchor": "top-right",
                "math.fontsize": 10.0,
                "math.color": "dunes.ink",
                "math.align": "left",
                "table.font": mono,
                "table.fontsize": 7.5,
                "table.header_fontweight": "regular",
                "table.header_case": "upper",
                "table.header_color": "dunes.muted",
                "table.rules": "rows",
                "table.rule_color": "dunes.ink",
                "table.outer_rule_width": 0.016,
                "table.inner_rule_width": 0.008,
                "table.padding_x": 0.25,
                "table.padding_y": 0.15,
                "footer.font": mono,
                "footer.fontsize": 5.0,
                "footer.color": "dunes.ink",
                "list.bullet.symbols": ["square", "dash", "square_outline"],
                "list.bullet.scale": 0.55,
            }
        )

        self._tone = "light"
        self._deck_title: str | None = None
        self._section: str | None = None
        self._section_count = 0

    def setup_layout(self) -> None:
        inset = 0.7 - self.margin
        self.layout.get("title").adjust_borders(
            left=inset, right=inset, top=-self.margin, bottom=0.8
        ).set_anchor_default("top-left")
        self.layout.get("content").adjust_borders(
            left=inset, right=inset, top=-0.8, bottom=-0.2
        )
        self.layout.get("footer").adjust_borders(left=inset, right=inset, bottom=-0.1)

    # --- Tone ---------------------------------------------------------------
    def on_directive(self, directive: Directive) -> None:
        """Set the tone of later slides, open a section slide, record the deck
        title, then run the base directive handling.
        """
        tone = directive.get("tone")
        if tone is not None:
            self._tone = self._checked_tone(tone, "the 'tone:' directive")
        if directive.get("cover"):
            self._deck_title = directive.get("title")
        section = directive.get("section")
        if section is not None:
            self._section = str(section)
            self._section_count += 1
            self._add_section_slide(self._section)
        super().on_directive(directive)

    def on_slide_start(self) -> None:
        """Open the slide on the deck's tone, as a cover or a content slide."""
        self._slide_kind = "cover" if self.current_slide.is_cover else "content"
        self._set_slide_tone(self._tone)

    def tone(self, name: str) -> None:
        """Set the tone of this slide alone, ``"light"`` or ``"dark"``.

        The first line of the slide: the title is built again in the tone's
        inks, and content added before the command raises.
        """
        self.check_first_line("tone")
        self._set_slide_tone(self._checked_tone(name, "'> tone'"))
        self.rebuild_title()

    @staticmethod
    def _checked_tone(name: object, where: str) -> str:
        if name not in ("light", "dark"):
            raise ValueError(f"{where} takes 'light' or 'dark', got {name!r}")
        return name

    def _set_slide_tone(self, tone: str) -> None:
        """Give the current slide ``tone``: the slide palette names take the
        hex of the tone's paper, inks and accent.
        """
        self._slide_tone = tone
        paper, ink, muted, raised = self._tone_colors(tone)
        accent = "dunes.dot_deep" if tone == "light" else "dunes.dot_pale"
        config.colors.set_multiple(
            {
                f"dunes.{role}": config.colors.get(name)
                for role, name in (
                    ("paper", paper),
                    ("ink", ink),
                    ("muted", muted),
                    ("raised", raised),
                    ("accent", accent),
                )
            }
        )

    @staticmethod
    def _tone_colors(tone: str) -> tuple[str, str, str, str]:
        """Return the paper, ink, muted ink and raised paper of ``tone``."""
        if tone == "light":
            return (
                "dunes.light_paper",
                "dunes.dark_paper",
                "dunes.light_muted",
                "dunes.light_raised",
            )
        return (
            "dunes.dark_paper",
            "dunes.light_paper",
            "dunes.dark_muted",
            "dunes.dark_raised",
        )

    # --- Background ---------------------------------------------------------
    def background(self) -> Group:
        """Return a copy of the backdrop of the current kind of slide."""
        seed = {"cover": 4, "content": 0}.get(self._slide_kind)
        if seed is None:
            seed = 9 + self._section_count % 3
        return self._backdrop(self._slide_kind, self._slide_tone, seed).copy()

    @functools.cache
    def _backdrop(self, kind: str, tone: str, seed: int) -> Group:
        """Return a slide backdrop: the tone's paper, with a dune on a cover
        (rising to the upper right) and on a section slide (across the lower
        half). ``seed`` varies the dune.
        """
        W, H = config.slide_width, config.slide_height
        group = Group(anchor="top-left")
        group.add(Rectangle(W, H, fill_color=self._tone_colors(tone)[0]))
        crests = {
            "cover": lambda X: (
                -2.8 + 0.35 * X + 0.012 * X**3 + 0.4 * np.sin(X * 0.7 + 1.0)
            ),
            "section": lambda X: (
                -1.2 + 0.12 * X + 0.7 * np.sin(X * 0.45 + 2.2 + seed)
            ),
        }
        if kind in crests:
            group.add(
                self._dune_image(
                    W, H, crests[kind], tone, seed=seed, pos=(-W / 2, H / 2)
                )
            )
        return group

    def _dune_image(self, width, height, crest, tone, *, seed, pos) -> Image:
        """Return a halftone dune of ``width`` x ``height`` cm, top-left at
        ``pos``, inked for a page of ``tone``.
        """
        second = "dunes.dot_deep" if tone == "light" else "dunes.dot_pale"
        colors = [config.colors.get("dunes.dot"), config.colors.get(second)]
        path = _dune_png(width, height, crest, colors, seed)
        return Image(str(path), width=width, height=height, pos=pos, anchor="top-left")

    # --- Cover and sections -------------------------------------------------
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the title top-left over one mono line per
        subtitle, the authors and date at the bottom left, and the logos.
        """
        W, H = config.slide_width, config.slide_height
        left, top = -W / 2 + self.margin, H / 2 - self.margin

        title_text = Text(
            title,
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            max_width=W * 0.62,
            line_gap=0.3,
        )
        self.fit_text_height([title_text], H * 0.45)
        stack: list[Element] = [title_text]
        subtitles = props.get("subtitle") or []
        for index, line in enumerate(
            [subtitles] if isinstance(subtitles, str) else subtitles
        ):
            stack += [
                VSpace(0.8 if index == 0 else 0.12),
                self._label(line, "cover.subtitle", max_width=W * 0.5),
            ]
        arrange(stack, pos=(left, top), anchor="top-left")

        elements = list(stack)
        meta = [
            self._label(
                ", ".join([part] if isinstance(part, str) else part),
                "cover.author",
                max_width=W * 0.3,
            )
            for part in (props.get("author"), props.get("date"))
            if part
        ]
        if meta:
            arrange(
                meta, pos=(left, -H / 2 + self.margin), anchor="bottom-left", gap=0.16
            )
            elements += meta
        logos = props.get("logos")
        if logos is not None:
            frame = Region.from_vertices((left, top), (-left, -top))
            elements += self.cover_logos(logos, frame)

        members = Group(children=elements)
        self.current_slide.add(members)
        return members

    def _add_section_slide(self, section: str) -> None:
        """Add an uncounted section slide in the other tone: the section number,
        the section name, and a dune across the lower half.
        """
        W, H = config.slide_width, config.slide_height
        left, top = -W / 2 + self.margin, H / 2 - self.margin

        self.new_slide(counted=False)
        self._slide_kind = "section"
        self._set_slide_tone("dark" if self._tone == "light" else "light")

        number = Text(
            f"{self._section_count:02d}",
            font=config.get("text.font"),
            fontsize=7.5,
            weight="regular",
            letter_spacing=0.08,
            fill_color="dunes.muted",
        )
        name = Text(
            section,
            font=config.get("cover.title.font"),
            fontsize=40,
            weight=config.get("cover.title.fontweight"),
            fill_color="dunes.ink",
            max_width=W * 0.6,
            line_gap=0.25,
        )
        self.fit_text_height([name], H * 0.4)
        arrange([number, VSpace(0.45), name], pos=(left, top), anchor="top-left")
        self.current_slide.add(Group([number, name]))
        self.end_slide()

    # --- Titles, headings, text ---------------------------------------------
    def add_title(self) -> Group:
        """Build the current slide's title: a light headline over a mono label."""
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
                line_gap=0.2,
            )
            title_region.add(title)
            members.add(title)

        if slide.subtitle is not None:
            subtitle_width = config.get("subtitle.max_width")
            if subtitle_width is None:
                subtitle_width = title_region.width
            title_region.add(VSpace(0.32))
            subtitle = self._label(slide.subtitle, "subtitle", max_width=subtitle_width)
            title_region.add(subtitle)
            members.add(subtitle)

        slide.add(members)
        return members

    def _label(self, text: str, role: str, **text_kwargs) -> Text:
        """Return ``text`` as an uppercase mono label in the ``role`` style."""
        return Text(
            text,
            case="upper",
            letter_spacing=0.06,
            font=config.get(f"{role}.font"),
            fontsize=config.get(f"{role}.fontsize"),
            weight=config.get(f"{role}.fontweight"),
            fill_color=config.get(f"{role}.color"),
            **text_kwargs,
        )

    def add_heading(self, level: int, text: str) -> Element:
        """Render an in-body heading as an uppercase mono label; a ``###`` one
        carries a hairline under it, spanning the text measure.
        """
        role = f"h{min(max(level, 3), 6)}"
        target_region = self.resolve_region("active")
        indent = self.content_indent
        width = min(target_region.width - indent, self.text_measure)
        label = self._label(text, role, max_width=width, pos=(0, 0), anchor="top-left")
        if role != "h3":
            label.set_anchor("center")
            label.indent = indent
            self.current_slide.add(label)
            target_region.add(label)
            return label

        rule_y = -_cap(config.get("h3.fontsize")) - 0.2
        rule = Line(
            (0, rule_y),
            (width, rule_y),
            stroke_color=config.get("h3.color"),
            stroke_width=0.012,
        )
        members = Group([label, rule])
        members.indent = indent
        self.current_slide.add(members)
        target_region.add(members)
        target_region.add(VSpace(0.15))
        return members

    def add_paragraph(self, text: str) -> Text:
        """Render a paragraph wrapped at the text measure."""
        width = self.resolve_region("active").width - self.content_indent
        return self.add_text(text, max_width=min(width, self.text_measure))

    def add_bullet_item(
        self,
        text: str,
        *,
        symbol=None,
        spacing: float | None = None,
        region: str = "active",
        color: str | None = None,
        **text_kwargs,
    ) -> Group:
        """Add one bullet item, its text wrapped at the text measure."""
        if symbol is None:
            symbol = self.bullet_for_level(self.list_level or 1)
        spacing = config.get("list.bullet.gap") if spacing is None else spacing
        _, bullet_width = self.make_bullet(symbol, config.get("text.color"))
        width = self.resolve_region(region).width - self.content_indent
        text_kwargs.setdefault(
            "max_width", min(width, self.text_measure) - bullet_width - spacing
        )
        return super().add_bullet_item(
            text,
            symbol=symbol,
            spacing=spacing,
            region=region,
            color=color,
            **text_kwargs,
        )

    # --- Footer -------------------------------------------------------------
    def add_footer(self, show_total: bool = False) -> Group:
        """Build the footer: the deck title, the running section, and the page
        number, as small uppercase mono labels.
        """
        footer_region = self.layout.get("footer")
        number = f"{self.current_slide.number:02d}"
        if show_total:
            if self.total_slides is None:
                raise ValueError(
                    "add_footer(show_total=True) needs a declared total in the "
                    "presentation"
                )
            number += f" / {self.total_slides:02d}"

        y = footer_region.center.y
        members = Group()
        for text, x, anchor in (
            (self._deck_title, footer_region.left.x, "center-left"),
            (
                self._section,
                footer_region.right.x - self.side_column_width,
                "center-left",
            ),
            (number, footer_region.right.x, "center-right"),
        ):
            if text:
                members.add(self._label(text, "footer", pos=(x, y), anchor=anchor))
        return members

    # --- Side column: metrics and the dune panel ------------------------
    def _side_column(self, width: float) -> Region:
        """Return a column ``width`` cm wide down the right side of the page,
        beside the title, and make the space left of it the active
        ``left_column``.
        """
        W, H = config.slide_width, config.slide_height
        content = self.layout.get("content")
        right = W / 2 - self.margin
        left = right - width
        bottom = self.layout.get("footer").top.y + 0.2
        column = Region.from_vertices((left, H / 2 - self.margin), (right, bottom))
        text_column = Region.from_vertices(
            (content.left.x, content.top.y),
            (left - self.side_column_gap, content.bottom.y),
        )
        text_column.set_anchor_default(content.anchor)
        text_column.set_arrange_gap(content.arrange_gap)
        self.layout.add("left_column", text_column)
        self.layout.set_active("left_column")
        return column

    def metrics(self, cards: list[tuple[str, str]], gap: float = 0.22) -> Group:
        """Stack metric cards down the right side of the page.

        ``cards`` lists ``(value, label)`` pairs, top to bottom. Each card
        carries its label, a hairline, and the value large at its foot. The
        space left of the cards becomes the active ``left_column`` region: the
        command comes before the slide's content.
        """
        self.check_first_line("metrics")
        if not cards:
            raise ValueError("'> metrics' needs at least one (value, label) pair")
        for index, card in enumerate(cards):
            if not (isinstance(card, (tuple, list)) and len(card) == 2):
                raise ValueError(
                    f"'> metrics': card {index + 1} is a (value, label) pair, "
                    f"got {card!r}"
                )
        column = self._side_column(self.side_column_width)
        card_height = (column.height - gap * (len(cards) - 1)) / len(cards)
        fill = (
            "dunes.light_paper" if self._slide_tone == "dark" else "dunes.light_raised"
        )
        ink = "dunes.dark_paper"
        value_size = min(44.0, card_height * 15.5)
        label_size = 6.5
        label_cap = _cap(label_size)
        pad = 0.17
        diamond = 0.065

        members = Group()
        left, top = column.left.x, column.top.y
        for index, (value, label) in enumerate(cards):
            y = top - index * (card_height + gap)
            mark_y = y - pad - label_cap / 2
            rule_y = y - pad - label_cap - 0.13
            members.add(
                Rectangle(
                    column.width,
                    card_height,
                    fill_color=fill,
                    pos=(left, y),
                    anchor="top-left",
                )
            )
            members.add(
                Polygon(
                    [
                        (left + pad, mark_y),
                        (left + pad + diamond, mark_y + diamond),
                        (left + pad + 2 * diamond, mark_y),
                        (left + pad + diamond, mark_y - diamond),
                    ],
                    fill_color=ink,
                )
            )
            members.add(
                Text(
                    str(label),
                    case="upper",
                    letter_spacing=0.06,
                    font=config.get("text.font"),
                    fontsize=label_size,
                    weight="regular",
                    fill_color=ink,
                    pos=(left + pad + 2 * diamond + 0.13, y - pad),
                    anchor="top-left",
                )
            )
            members.add(
                Line(
                    (left + pad, rule_y),
                    (left + column.width - pad, rule_y),
                    stroke_color=ink,
                    stroke_width=0.012,
                )
            )
            members.add(
                Text(
                    str(value),
                    font=config.get("title.font"),
                    weight=300,
                    fontsize=value_size,
                    fill_color=ink,
                    pos=(left + pad, y - card_height + pad),
                    anchor="bottom-left",
                )
            )
        self.current_slide.add(members)
        return members

    def dune_panel(self) -> Group:
        """Fill the right side of the page with a panel of halftone dune.

        The space left of the panel becomes the active ``left_column`` region:
        the command comes before the slide's content.
        """
        self.check_first_line("dune panel")
        column = self._side_column(self.panel_width)
        width, height = column.width, column.height
        corner = column.get_anchor_point("top-left")
        members = Group(
            [
                Rectangle(
                    width,
                    height,
                    fill_color="dunes.raised",
                    pos=corner,
                    anchor="top-left",
                ),
                self._dune_image(
                    width,
                    height,
                    lambda X: 0.55 * X + height * 0.3 + 0.35 * np.sin(X * 1.1),
                    self._slide_tone,
                    seed=2,
                    pos=corner,
                ),
            ]
        )
        self.current_slide.add(members)
        return members

    # --- Numbered steps -----------------------------------------------------
    def add_steps(self, blocks: list, args: str) -> Group:
        """Render a ``markdown steps`` body as numbered columns.

        Each ``###`` heading opens a column: a hairline across its top, the
        column number large, the heading as a mono label, and the blocks up to
        the next heading at the foot of the column. ``args`` takes
        ``height=`` (cm, the block's height) and ``region=``.
        """
        props = eval_props(args)
        height = props.pop("height", self.steps_height)
        target_region = self.resolve_region(props.pop("region", "active"))
        if props:
            raise ValueError(
                f"markdown steps: unknown option(s) {', '.join(map(repr, props))}; "
                "valid: 'height', 'region'"
            )

        columns: list[tuple[str, list[str]]] = []
        for block in blocks:
            match block:
                case Heading(3, inlines):
                    columns.append((inlines_to_markdown(inlines), []))
                case Paragraph(inlines) if columns:
                    columns[-1][1].append(inlines_to_markdown(inlines))
                case BulletList(items) | OrderedList(_, items) if columns:
                    columns[-1][1].extend(
                        inlines_to_markdown(item.blocks[0].inlines) for item in items
                    )
                case _ if not columns:
                    raise ValueError(
                        "markdown steps: every step opens with a '###' heading; "
                        "the body starts with something else"
                    )
                case _:
                    raise ValueError(
                        "markdown steps: a step holds paragraphs and lists only, "
                        f"got a {type(block).__name__}"
                    )

        indent = self.content_indent
        width = target_region.width - indent
        gap = 0.35
        column_width = (width - gap * (len(columns) - 1)) / len(columns)
        number_size, label_size = 34.0, 7.0
        label_top = -0.32 - _cap(number_size) - 0.4
        ink = config.get("text.color")

        members = Group([VSpace(height, pos=(0, 0), anchor="top-left")])
        for index, (heading, body) in enumerate(columns):
            x = index * (column_width + gap)
            members.add(
                Line(
                    (x, 0), (x + column_width, 0), stroke_color=ink, stroke_width=0.012
                )
            )
            members.add(
                Text(
                    f"{index + 1:02d}",
                    font=config.get("title.font"),
                    weight=300,
                    fontsize=number_size,
                    fill_color=ink,
                    pos=(x, -0.32),
                    anchor="top-left",
                )
            )
            members.add(
                Text(
                    heading,
                    case="upper",
                    letter_spacing=0.06,
                    font=config.get("text.font"),
                    fontsize=label_size,
                    weight="regular",
                    fill_color=ink,
                    max_width=column_width - 0.2,
                    line_gap=0.18,
                    pos=(x, label_top),
                    anchor="top-left",
                )
            )
            if body:
                members.add(
                    Text(
                        "\\\n".join(body),
                        font=config.get("text.font"),
                        fontsize=config.get("text.fontsize") - 0.5,
                        fill_color=ink,
                        max_width=column_width - 0.2,
                        line_gap=0.15,
                        pos=(x, -height),
                        anchor="bottom-left",
                    )
                )
        members.indent = indent
        self.current_slide.add(members)
        target_region.add(members)
        return members
