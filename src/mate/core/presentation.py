from __future__ import annotations

from pathlib import Path

from ..backends.typst import (
    DOCUMENT_SUFFIXES,
    _bundled_font_directory,
    _bundled_font_families,
    check_output_suffix,
)
from ..backends.typst import TypstRenderer as _Renderer
from ..composition.checks import (
    Collision,
    find_collisions,
    find_overflows,
    find_widows,
    log_collisions,
    log_overflows,
    log_widows,
)
from ..config import config
from ..log import logger
from ..parser.ir import FrontMatter
from .registry import id_registry
from .slide import Slide, Snapshot
from .template import PresentationTemplateBase


def _numbered_files(path: Path) -> dict[Path, int]:
    """Return the files a ``{n}`` in the name of ``path`` numbers, each with
    its modification time in nanoseconds; none for a name with no ``{n}``."""
    prefix, placeholder, suffix = path.name.partition("{n}")
    if not placeholder:
        return {}
    return {
        entry: entry.stat().st_mtime_ns
        for entry in path.parent.iterdir()
        if entry.name.startswith(prefix)
        and entry.name.endswith(suffix)
        and entry.name[len(prefix) : len(entry.name) - len(suffix)].isdigit()
    }


class Presentation(PresentationTemplateBase):
    """Top-level presentation built on a template."""

    def __new__(cls, *args, **kwargs):
        if cls is Presentation and config.templates:
            from ..templates import load_template

            templates = [load_template(name) for name in config.templates]
            cls = type("Presentation", (cls, *templates), {})
        return super().__new__(cls)

    def __init__(
        self,
        name: str,
        width: float | None = None,
        height: float | None = None,
        total_slides: int | None = None,
        frontmatter: FrontMatter | None = None,
    ) -> None:
        self.name: str = name
        self.total_slides: int | None = total_slides
        self._frontmatter: FrontMatter = frontmatter or FrontMatter()
        if width is not None:
            config.set("slide.width", float(width))
        if height is not None:
            config.set("slide.height", float(height))
        self._load_fonts()
        super().__init__()
        self.width: float = config.slide_width
        self.height: float = config.slide_height
        self.slides: list[Slide] = []
        self.current_slide: Slide | None = None
        self.slide_counter: int = 0
        self._renderer = _Renderer()

    def _load_fonts(self) -> None:
        """Add to ``config.fonts`` the bundled families the presentation names.

        They are the ``fonts`` of its templates, the ``fonts`` of its front
        matter, and the bundled ones its front matter gives to a font key of
        ``config`` (``text.font``, ``table.header_font``). A name in a
        ``fonts`` list that is not a bundled family raises
        :class:`ValueError`.
        """
        declared = [*self._declared_fonts(), *self._frontmatter.fonts]
        unknown = [name for name in declared if _bundled_font_directory(name) is None]
        if unknown:
            raise ValueError(
                f"'fonts' lists families that mate does not include: "
                f"{', '.join(unknown)}. A font of your own goes in 'font_paths', and "
                f"the ones built into Typst need no entry. Families included: "
                f"{', '.join(sorted(_bundled_font_families()))}."
            )
        from_config = [
            value
            for key, value in self._frontmatter.config.items()
            if key.endswith("font")
            and isinstance(value, str)
            and _bundled_font_directory(value) is not None
        ]
        config.fonts = list(dict.fromkeys([*config.fonts, *declared, *from_config]))

    def new_slide(
        self,
        title: str | None = None,
        subtitle: str | None = None,
        is_cover: bool = False,
        counted: bool | None = None,
    ) -> Slide:
        """Create, attach, and return a fresh open slide.

        The template's :meth:`on_slide_start` runs once the slide is the
        current one, numbered, with the active region and the region anchors
        reset. ``counted`` says whether the slide takes
        a number: ``None`` (default) counts every slide but a cover
        (``is_cover``). A counted slide advances ``slide_counter`` and takes
        its value as ``number``; :meth:`adjust_slide_count` moves the counter
        while the slide is open, and :meth:`end_slide` builds the footer from
        the number that stands then.
        """
        id_registry.clear()
        slide = Slide(title, subtitle, is_cover, counted)
        self.slides.append(slide)
        self.current_slide = slide
        if slide.counted:
            self.slide_counter += 1
            slide.number = self.slide_counter
        self.layout.reset_active()
        logger.debug(
            rf"[yellow]NEW SLIDE[/yellow] ({len(self.slides)}) {title!r}",
            extra={"markup": True, "highlighter": None},
        )
        self._run_template_hook("on_slide_start")
        return slide

    def adjust_slide_count(self, delta: int) -> None:
        """Add ``delta`` to the slide counter, the current slide's number with it.

        ``> adjust slide count : -1`` on a slide gives it the number of the
        slide before it, and every later slide follows on from there: a slide
        duplicated and edited by hand stands in for a reveal step. The
        declared total the command line computes carries the same deltas.
        """
        self.slide_counter += delta
        if self.current_slide.counted:
            self.current_slide.number = self.slide_counter

    def pause(self) -> None:
        """Split the current slide: open a new reveal step.

        Content added after a ``pause`` lands on a later page; sealing the
        slide produces one page per reveal step, each showing the cumulative
        content up to that step.
        """
        self.current_slide.pause()

    def end_slide(self) -> None:
        """Arrange every region, seal the slide into snapshots, then clear regions.

        The template's :meth:`background` element, when any, becomes the
        first root of the first reveal step, built from the state the slide's
        own commands left; it takes a ``z_order`` of ``-inf``, behind
        everything, unless it carries one of its own. A counted slide then
        gets its footer, on the first reveal step, with
        the number that stands once the slide's own commands have run. The
        regions are arranged once over the slide's full content, so every
        position is baked before any page is rendered. With ``title.fit``
        on, the title of a ``title`` region whose stack is taller than the
        region is set smaller and that region arranged again. The template's
        :meth:`on_slide_arranged` runs on the result, the roots it adds
        landing on the first reveal step; each reveal step is then
        rendered as a :class:`Snapshot` of its cumulative root elements, with
        the animation the step plays. The cleared regions are reused by the
        next slide.
        """
        slide = self.current_slide
        number = self.slides.index(slide) + 1
        background = self.background()
        if background is not None:
            if background.get_z_order() is None:
                background.set_z_order(float("-inf"))
            slide.steps[0].insert(0, background)
            slide.background = background
        if config.get("footer.show") and slide.counted:
            footer = self.add_footer(show_total=config.get("footer.show_total"))
            slide.steps[0].append(footer)
        for region in self.layout.regions.values():
            region.arrange()
        if config.get("title.fit"):
            self._fit_title()
        self._run_slide_arranged_hook()
        if config.get("warn.overflow"):
            log_overflows(
                find_overflows(self.layout, self._alternate_slots), f"Slide {number}"
            )
        if config.get("warn.widows"):
            self._warn_widows(number)
        self._resolve_overwrites()
        self._resolve_alternates()
        self._resolve_modifies()
        if config.get("warn.collisions"):
            self._warn_collisions(number)
        canvas = (self.width, self.height)
        states = list(slide.reveal_states())
        animations = self._renderer.render_animations(slide.animations, states, canvas)
        slide.snapshots = [
            Snapshot(placements, animations.get(step))
            for step, placements in enumerate(
                self._renderer.render_snapshots(states, canvas)
            )
        ]
        slide.animations = []
        self.layout.remove_all_elements()
        suffix = f" ([u]{slide.title}[/u])" if slide.title else ""
        logger.info(
            rf"[yellow b]Generating[/yellow b] Slide {number}{suffix}",
            extra={"markup": True, "highlighter": None},
        )

    def _run_slide_arranged_hook(self) -> None:
        """Run :meth:`on_slide_arranged` and move every root it adds to the
        slide's first reveal step."""
        slide = self.current_slide
        before = {id(el) for step in slide.steps for el in step}
        self._run_template_hook("on_slide_arranged")
        for step in slide.steps[1:]:
            added = [el for el in step if id(el) not in before]
            for el in added:
                step.remove(el)
            slide.steps[0].extend(added)

    def _warn_widows(self, number: int) -> None:
        """Log a warning for each paragraph of this slide ending in a short line.

        The title region is left out: a title split over two lines is a break
        the author chose. A cover carries no prose and is skipped whole.
        """
        if self.current_slide.is_cover:
            return
        prose = [
            el
            for name, region in self.layout.regions.items()
            if name != "title"
            for el in region.elements
        ]
        log_widows(
            find_widows(prose, config.get("warn.widow_min_words")),
            f"Slide {number}",
        )

    def _warn_collisions(self, number: int) -> None:
        """Log a warning for each pair of drawn boxes crossing on this slide.

        Walks every reveal step with the elements it hides and reports a pair
        once, on the first step it appears in. The slide background is left
        out: it sits behind the content by design.
        """
        seen: set[tuple[int, int]] = set()
        collisions: list[Collision] = []
        slide = self.current_slide
        for roots, hidden in slide.reveal_states():
            content = [root for root in roots if root is not slide.background]
            for a, b, area in find_collisions(content, hidden):
                key = (id(a), id(b))
                if key not in seen:
                    seen.add(key)
                    collisions.append((a, b, area))
        log_collisions(collisions, f"Slide {number}")

    def write(
        self,
        path: str | Path | None = None,
        ppi: float | None = None,
        sheet: bool = False,
    ) -> None:
        """Compile the closed slides into a file at ``path``.

        ``path`` defaults to ``<name>.pdf`` in the working directory; its
        suffix picks the output format: ``.pdf``, ``.png``, ``.svg`` or
        ``.html``, in lowercase. A ``.html`` path writes one self-contained
        file that shows a page at a time and plays the videos and the
        animations (see :func:`mate.html.write_html`). ``ppi`` is the
        resolution of a ``.png`` in pixels per inch and is unused by the other
        formats. ``sheet`` writes every page into one ``.png``, in rows of
        three, at a resolution of its own, and takes no other suffix. Raises on
        any other suffix, if any slide is still open (call
        :meth:`Presentation.end_slide` first) or, when ``total_slides`` was
        declared, if the slide counter ends anywhere else. A page file a
        build before this one numbered and this one does not write is removed.
        """
        path = Path(path) if path is not None else Path(f"{self.name}.pdf")
        suffixes = (".png",) if sheet else (*DOCUMENT_SUFFIXES, ".html")
        check_output_suffix(path, suffixes, "Presentation.write")
        open_count = sum(not s.is_sealed for s in self.slides)
        if open_count:
            raise RuntimeError(
                f"{open_count} slide(s) still open; call .end_slide() before write()."
            )
        if self.total_slides is not None and self.slide_counter != self.total_slides:
            raise RuntimeError(
                f"the presentation declares {self.total_slides} slide(s) (its '#' "
                f"headings, adjusted by its '> adjust slide count' lines) but the counter "
                f"reached {self.slide_counter}. A slide a template builds from a "
                "hook passes counted=False to new_slide; a heading slide swallowed "
                "by an unclosed fence is never built."
            )
        logger.info(
            rf"[yellow b]Compiling[/yellow b] [magenta]{path}[/magenta]",
            extra={"markup": True, "highlighter": None},
        )
        snapshots = [snap for s in self.slides for snap in s.snapshots]
        pages = [snap.placements for snap in snapshots]
        canvas = (self.width, self.height)
        if sheet:
            self._renderer.compile_sheet(pages, canvas, path)
        elif path.suffix == ".html":
            from ..html import write_html

            deck = self._renderer.compile_svg_deck(
                pages, canvas, [snap.animation for snap in snapshots]
            )
            write_html(
                path,
                Path(self.name).name,
                canvas,
                deck.pages,
                [n for n, s in enumerate(self.slides) for _ in s.snapshots],
                deck.definitions,
                deck.videos,
                deck.animations,
            )
        else:
            numbered = _numbered_files(path)
            self._renderer.compile_document(pages, canvas, path, ppi)
            for old, modified in numbered.items():
                if old.stat().st_mtime_ns == modified:
                    old.unlink()
        logger.info(
            "[green b]Ready[/green b]",
            extra={"markup": True, "highlighter": None},
        )
