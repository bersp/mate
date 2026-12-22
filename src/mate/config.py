"""Process-global configuration singleton: slide size, color palette, and template stack."""

from __future__ import annotations

import logging
import re

_HEX_RE = re.compile(r"#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})")

# Default values templates may read via ``config.get``. Keys are dotted
# paths; a template either uses the default or hardcodes its own literal.
#
# Typography keys follow ``<role>.<dimension>``: every typographic role
# (``text``, ``title``, ``subtitle``, ``math``) carries the dimensions it needs
# (``font``, ``fontweight``, ``fontsize``, ``color``). In-body ``###``..
# ``######`` headings map to the ``h3``..``h6`` roles by their markdown level;
# a level past 6 uses ``h6``.
# ``title.max_width`` and ``subtitle.max_width`` cap the line width in cm of the
# two blocks the title region holds; ``None`` wraps each to that region's width.
# ``title.fit`` sets the title smaller when the stack of the title region is
# taller than the region, every other element of the stack keeping its size;
# ``title.fit_min_scale`` is the smallest scale the title takes.
#
# The ``warn.*`` keys are the build-time checks, each off by default and each
# reporting through the logger. ``warn.overflow`` names every region whose
# arranged content is larger than the region itself; ``warn.collisions`` names
# the pairs of drawn boxes that cross; ``warn.widows`` names the paragraphs
# whose last line carries ``warn.widow_min_words`` words or fewer.
# The cover splits into ``cover.title``, ``cover.subtitle`` and ``cover.author``
# roles, each carrying the same dimensions. The font/size literals are kept in sync
# with ``typst query`` on a blank doc so the rendered output never relies on
# Typst's implicit fallback; ``color`` is a palette name resolved via
# ``config.colors``.
# ``cover.logos.*`` sets the row of images a cover's ``logos`` property names:
# ``cover.logos.anchor`` is one of the nine anchors, the point of the cover
# frame the row sits at; ``cover.logos.height`` is the cm height of each logo
# and ``cover.logos.gap`` the cm between two of them.
#
# ``code.*`` styles code blocks. ``code.theme`` maps each syntax role to the
# property dict applied to its tokens (any ``set_<prop>`` of a ``Text`` leaf);
# a role left out inherits ``code.color``. ``code.line_height`` is the
# vertical step between lines in multiples of the font size.
# ``code.header_bg_color`` and ``code.title_color`` style the header bar a
# ``title`` opens above the code.
# ``code.inline.*`` styles inline code, a backtick span in running text.
# ``code.inline.font`` and ``code.inline.color`` are its font and its color;
# at ``None`` the span takes Typst's raw font and the color of the text around
# it. ``code.inline.bg_color`` draws the span on a filled box with rounded
# corners, sized in proportion to the font; ``None`` draws no box.
#
# ``table.*`` styles tables. ``table.font``, ``table.fontweight``,
# ``table.fontsize`` and ``table.color`` set the cells; each takes the
# ``text.*`` value of the same dimension at ``None``. ``table.header`` styles
# the first row as a header, in ``table.header_font``,
# ``table.header_fontweight`` and ``table.header_color`` over a
# ``table.header_bg_color`` fill; a font at ``None`` is the table's, a color at
# ``None`` is ``table.color`` and a fill at ``None`` draws nothing.
# ``table.header_case`` (``upper`` or ``lower``) transforms the header's text;
# ``None`` leaves it as authored.
# ``table.rules`` names the rules drawn: ``horizontal`` (one above the table,
# one under the header, one below the table), ``rows`` (those and one between
# every two rows), ``grid`` (a frame and every cell boundary) or ``none``.
# ``table.outer_rule_width`` is the cm width of the rules around the table and
# ``table.inner_rule_width`` of the ones inside it; ``table.rule_color`` at
# ``None`` is ``table.color``. ``table.padding_x`` and ``table.padding_y`` are
# the cm between a cell's text and the cell's edges. ``table.bg_color`` fills
# the whole table and ``table.stripe_color`` every second body row;
# ``table.corner_radius`` rounds the fills and the frame.
# ``table.column_align`` is the alignment of a column that names none and
# ``table.vertical_align`` (``top``, ``center`` or ``bottom``) places a cell
# shorter than its row.
#
# ``list.bullet.symbols`` gives the bullet symbol per nesting level (index 0 is
# the first level); a level past the list reuses the last entry. Each symbol is
# a key of a template's ``bullet_symbols`` catalog. ``circle_outline`` and
# ``square_outline`` are hollow, stroked with ``list.bullet.outline_width``;
# ``dash`` is a bar ``list.bullet.dash_thickness`` tall.
#
# ``arrow.tip`` names an ``Arrow``'s default end marker: ``triangle``,
# ``hook`` or ``bar``. ``arrow.gap`` is the cm an arrow stops short of each
# of its endpoints: the drawn tip and tail sit that far inside ``start`` and
# ``end``, clear of the boxes those points lie on.
#
# Each arrow end marker carries its own dimensions. The solid triangle takes
# ``arrow.triangle.length`` and ``arrow.triangle.width``, cm along and across
# the shaft; the open V takes ``arrow.hook.length``, the cm of one wing, and
# ``arrow.hook.opening_angle``, the degrees between a wing and the shaft; the
# bar takes ``arrow.bar.width``, cm across the shaft.
#
# ``video.*`` sets how a video plays in an output that plays it:
# ``video.autoplay`` starts it when its slide shows, ``video.loop`` restarts it
# at the end, ``video.muted`` silences it and ``video.controls`` shows the
# player controls. ``video.embed`` stores the video inside the HTML file when
# on and references it by a path relative to the HTML file when off.
# ``video.align`` is the default ``align`` of an ``add video``.
#
# ``animation.*`` sets how an ``animate`` plays: ``animation.duration`` is the
# seconds it lasts and ``animation.easing`` its easing curve when the call
# names neither, and ``animation.fps`` is the number of states sampled per
# second.
_DEFAULTS: dict[str, object] = {
    "slide.width": 16.0,
    "slide.height": 9.0,
    "region.full_with_margins.margins": 0.7,
    "region.default": "content",
    "region.content.anchor": "top-left",
    "region.content.arrange_gap": 0.25,
    "arrange.gap": 0.2,
    "warn.overflow": False,
    "warn.collisions": False,
    "warn.widows": False,
    "warn.widow_min_words": 2,
    "line.stroke_width": 0.05,
    "arrow.tip": "hook",
    "arrow.gap": 0.15,
    "arrow.triangle.length": 0.25,
    "arrow.triangle.width": 0.2,
    "arrow.hook.length": 0.2,
    "arrow.hook.opening_angle": 45.0,
    "arrow.bar.width": 0.2,
    "image.align": "center",
    "video.autoplay": True,
    "video.loop": True,
    "video.muted": False,
    "video.controls": True,
    "video.embed": True,
    "video.align": "center",
    "animation.duration": 0.6,
    "animation.easing": "ease-in-out",
    "animation.fps": 60,
    "typst.preamble": "",
    "text.font": "libertinus serif",
    "text.fontweight": "regular",
    "text.fontsize": 12.0,
    "text.color": "black",
    "text.line_gap": 0.25,
    "title.font": "libertinus serif",
    "title.fontweight": "bold",
    "title.fontsize": 14.0,
    "title.color": "black",
    "title.max_width": None,
    "title.fit": True,
    "title.fit_min_scale": 0.6,
    "subtitle.font": "libertinus serif",
    "subtitle.fontweight": "regular",
    "subtitle.fontsize": 12.0,
    "subtitle.color": "darker_gray",
    "subtitle.max_width": None,
    "h3.font": "libertinus serif",
    "h3.fontweight": "bold",
    "h3.fontsize": 13.0,
    "h3.color": "black",
    "h4.font": "libertinus serif",
    "h4.fontweight": "bold",
    "h4.fontsize": 12.0,
    "h4.color": "black",
    "h5.font": "libertinus serif",
    "h5.fontweight": "bold",
    "h5.fontsize": 11.0,
    "h5.color": "black",
    "h6.font": "libertinus serif",
    "h6.fontweight": "bold",
    "h6.fontsize": 10.0,
    "h6.color": "black",
    "cover.title.font": "libertinus serif",
    "cover.title.fontweight": "bold",
    "cover.title.fontsize": 14.0,
    "cover.title.color": "black",
    "cover.subtitle.font": "libertinus serif",
    "cover.subtitle.fontweight": "regular",
    "cover.subtitle.fontsize": 12.0,
    "cover.subtitle.color": "black",
    "cover.author.font": "libertinus serif",
    "cover.author.fontweight": "regular",
    "cover.author.fontsize": 12.0,
    "cover.author.color": "black",
    "cover.logos.anchor": "bottom-right",
    "cover.logos.height": 0.9,
    "cover.logos.gap": 0.5,
    "math.font": "Libertinus Math",
    "math.fontweight": "regular",
    "math.fontsize": 12.0,
    "math.color": "black",
    "math.align": "center",
    "code.font": "DejaVu Sans Mono",
    "code.fontweight": "regular",
    "code.fontsize": 10.0,
    "code.color": "black",
    "code.bg_color": "lightest_gray",
    "code.padding": 0.35,
    "code.corner_radius": 0.1,
    "code.line_height": 1.25,
    "code.numbers": False,
    "code.numbers_start": 1,
    "code.numbers_color": "gray",
    "code.header_bg_color": "lighter_gray",
    "code.title_color": "dark_gray",
    "code.theme": {
        "keyword": {"color": "purple"},
        "string": {"color": "green"},
        "comment": {"color": "gray", "style": "italic"},
        "number": {"color": "orange"},
        "function": {"color": "blue"},
        "builtin": {"color": "aqua"},
        "decorator": {"color": "red"},
    },
    "code.inline.font": None,
    "code.inline.color": None,
    "code.inline.bg_color": None,
    "table.font": None,
    "table.fontweight": None,
    "table.fontsize": None,
    "table.color": None,
    "table.header": True,
    "table.header_font": None,
    "table.header_fontweight": "bold",
    "table.header_case": None,
    "table.header_color": None,
    "table.header_bg_color": None,
    "table.rules": "horizontal",
    "table.rule_color": None,
    "table.outer_rule_width": 0.035,
    "table.inner_rule_width": 0.018,
    "table.padding_x": 0.3,
    "table.padding_y": 0.18,
    "table.bg_color": None,
    "table.stripe_color": None,
    "table.corner_radius": 0.0,
    "table.column_align": "left",
    "table.vertical_align": "top",
    "list.bullet.symbols": ["circle", "dash", "circle_outline"],
    "list.bullet.scale": 0.7,
    "list.bullet.gap": 0.15,
    "list.bullet.dash_thickness": 0.04,
    "list.bullet.outline_width": 0.04,
    "footer.show": True,
    "footer.show_total": False,
    "footer.font": "libertinus serif",
    "footer.fontweight": "regular",
    "footer.fontsize": 9.0,
    "footer.color": "dark_gray",
}

_DEFAULT_PALETTE: dict[str, str] = {
    "black": "#2b3339",
    "darkest_gray": "#323B41",
    "darker_gray": "#3A454A",
    "dark_gray": "#4C5B6A",
    "gray": "#ADBCC1",
    "lighter_gray": "#D8E2E9",
    "lightest_gray": "#E5EAF0",
    "white": "#ECF0F4",
    "red": "#C95E61",
    "orange": "#E69875",
    "yellow": "#DBBC7F",
    "green": "#689C6E",
    "aqua": "#73AD9C",
    "blue": "#6F8AA6",
    "purple": "#B891B0",
}


class Colors:
    """Named color palette mapping logical names to hex strings."""

    def __init__(self) -> None:
        self._palette: dict[str, str] = {}
        self.set_multiple(_DEFAULT_PALETTE)

    def get(self, name: str) -> str:
        """Return the hex string for ``name``.

        A palette name resolves to its hex; a literal hex string passes
        through unchanged. Anything else raises :class:`ValueError`.
        """
        if name in self._palette:
            return self._palette[name]
        if _HEX_RE.fullmatch(name):
            return name
        defined = ", ".join(sorted(self._palette))
        hint = (
            f" A name like {name!r} comes from a template, defined once the "
            "presentation loads it: a figure file using one runs under "
            "'mate slides.md --figure file.py'."
            if "." in name
            else ""
        )
        raise ValueError(
            f"{name!r} is not a defined color nor a hex string.{hint} "
            f"Defined colors: {defined}."
        )

    def set(self, name: str, hex_value: str) -> None:
        """Set ``name`` to ``hex_value``."""
        self._palette[name] = hex_value

    def items(self) -> dict[str, str]:
        """Return every defined name and its hex string."""
        return dict(self._palette)

    def set_multiple(self, colors: dict[str, str]) -> None:
        """Set each ``name``/``hex_value`` entry of ``colors``."""
        self._palette.update(colors)


class Config:
    """Process-global configuration knobs."""

    def __init__(self) -> None:
        self.colors: Colors = Colors()
        self.templates: list[str] = []
        # Families of the ``fonts/`` directory that Typst is given.
        self.fonts: list[str] = ["Libertinus Math"]
        # Extra directories of font files, given to Typst whole.
        self.font_paths: list[str] = []
        self._defaults: dict[str, object] = dict(_DEFAULTS)

    @property
    def slide_width(self) -> float:
        return float(self._defaults["slide.width"])

    @property
    def slide_height(self) -> float:
        return float(self._defaults["slide.height"])

    def set_debug(self, enabled: bool) -> None:
        """Enable or disable DEBUG narration on the ``mate`` logger."""
        logging.getLogger("mate").setLevel(logging.DEBUG if enabled else logging.INFO)

    def get(self, key: str) -> object:
        """Return the value registered under ``key``.

        An undefined key raises :class:`ValueError`.
        """
        if key not in self._defaults:
            raise self._undefined_key_error(key)
        return self._defaults[key]

    def _undefined_key_error(self, key: str) -> ValueError:
        """Return the error for the undefined ``key``.

        Its message lists the defined keys of the namespace ``key`` opens
        with, or every defined key when that namespace holds none.
        """
        namespace = key.split(".", 1)[0]
        related = self.keys_under(namespace)
        if related:
            return ValueError(
                f"{key!r} is not a defined config key. Defined keys under "
                f"{namespace!r}: {', '.join(related)}."
            )
        defined = ", ".join(sorted(self._defaults))
        return ValueError(
            f"{key!r} is not a defined config key. Defined keys: {defined}."
        )

    def set(self, key: str, value: object) -> None:
        """Override the default for ``key`` process-wide."""
        self._defaults[key] = value

    def set_multiple(self, values: dict[str, object]) -> None:
        """Override the default for each ``key``/``value`` entry process-wide."""
        self._defaults.update(values)

    def items(self) -> dict[str, object]:
        """Return every defined key and its current value."""
        return dict(self._defaults)

    def keys_under(self, namespace: str) -> list[str]:
        """Return the defined keys of ``namespace``, sorted."""
        prefix = f"{namespace}."
        return sorted(key for key in self._defaults if key.startswith(prefix))

    def apply_overrides(self, values: dict[str, object]) -> None:
        """Set each key in ``values`` after checking it is defined.

        An undefined key raises :class:`ValueError` before any value is set.
        """
        for key in values:
            if key not in self._defaults:
                raise self._undefined_key_error(key)
        self._defaults.update(values)


config = Config()
