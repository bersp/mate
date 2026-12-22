from __future__ import annotations

import inspect
import runpy
import sys
import traceback
from collections.abc import Callable
from functools import cache
from itertools import cycle
from pathlib import Path

from ..composition.arrange import ALIGN_FRACTION, arrange
from ..composition.layout import Layout, Region
from ..composition.utils import layout_to_group
from ..config import config
from ..core.drawable import Drawable
from ..elements.code import Code
from ..elements.group import Group
from ..elements.image import Image
from ..elements.picture import Picture
from ..elements.shapes import Circle, Ellipse, Line, Rectangle
from ..elements.spacing import VSpace
from ..elements.table import Table
from ..elements.text import Text
from ..elements.video import Video
from ..parser.ir import (
    Block,
    BulletList,
    CodeBlock,
    FencedBlock,
    Heading,
    ListItem,
    MathBlock,
    MethodCall,
    OrderedList,
    Paragraph,
    ParsedSlide,
    PythonBlock,
    TableBlock,
)
from ..parser.serialize import inlines_to_markdown
from .animation import (
    AnimationSamples,
    AnimationTiming,
    Update,
    interpolate_props,
    resolve_easing,
)
from .authoring import deck_namespace, eval_call, eval_props, start_deck_namespace
from .figure import Figure
from .registry import IDKey, id_registry
from .directive import Directive
from .vec import Vec, VecLike
from .element import (
    Anchor,
    Element,
    HAlign,
    anchor_offsets,
    bbox_anchor_point,
    measure_all,
    union_bbox,
)


def check_placement_options(operation: str, floating: bool, options: dict) -> None:
    """Raise when ``pos`` or ``anchor`` is set on content a region stacks.

    ``operation`` opens the message with the command's spelling (``"add
    image"``), ``floating`` is the command's own flag and ``options`` its
    keyword arguments. Only a floating element carries its own placement; a
    region's :meth:`~mate.composition.layout.Region.arrange` writes the
    position of everything it stacks. Raises :class:`ValueError` naming the
    options set.
    """
    if floating:
        return
    names = [f"{name!r}" for name in ("pos", "anchor") if options.get(name) is not None]
    if names:
        raise ValueError(
            f"{operation}: pass floating=True to set {' and '.join(names)}."
        )


@cache
def _fence_options(
    element_class: type[Element], base_class: type[Element]
) -> frozenset[str]:
    """Return the keyword parameters a fence's options may set on ``element_class``.

    The named parameters every ``__init__`` from ``element_class`` down to
    ``base_class`` declares, minus the first, which is the fence body itself.
    ``base_class`` spells out every parameter it takes and closes the walk; a
    subclass names its own and passes the rest through ``**kwargs``.
    """
    options: set[str] = set()
    for klass in element_class.__mro__:
        init = klass.__dict__.get("__init__")
        if init is not None:
            parameters = list(inspect.signature(init).parameters.items())
            options.update(
                name
                for name, param in parameters[2:]
                if param.kind not in (param.VAR_KEYWORD, param.VAR_POSITIONAL)
            )
        if klass is base_class:
            break
    return frozenset(options)


# Built-in bullet-symbol builders. Each takes the target longest-dimension
# ``size`` and a ``color`` and returns a finished :class:`Drawable`. A template
# copies this into ``self.bullet_symbols`` and adds its own by name.
BulletSymbolBuilder = Callable[[float, str], Drawable]


def _bullet_square(size: float, color: str) -> Drawable:
    shape = Rectangle(size, size)
    shape.set_fill_color(color)
    return shape


def _bullet_square_outline(size: float, color: str) -> Drawable:
    return Rectangle(
        size,
        size,
        fill_opacity=0,
        stroke_color=color,
        stroke_width=config.get("list.bullet.outline_width"),
    )


def _bullet_circle(size: float, color: str) -> Drawable:
    shape = Circle(size / 2)
    shape.set_fill_color(color)
    return shape


def _bullet_circle_outline(size: float, color: str) -> Drawable:
    return Circle(
        size / 2,
        fill_opacity=0,
        stroke_color=color,
        stroke_width=config.get("list.bullet.outline_width"),
    )


def _bullet_dash(size: float, color: str) -> Drawable:
    shape = Rectangle(size, config.get("list.bullet.dash_thickness"))
    shape.set_fill_color(color)
    return shape


_BUILTIN_BULLET_SYMBOLS: dict[str, BulletSymbolBuilder] = {
    "square": _bullet_square,
    "square_outline": _bullet_square_outline,
    "circle": _bullet_circle,
    "circle_outline": _bullet_circle_outline,
    "dash": _bullet_dash,
}


# A stack taller than its room by less than this fits.
_FIT_TOLERANCE = 0.01  # cm


def _scale_text_size(text: Text, scale: float) -> None:
    """Multiply the font size and the line gap of ``text`` and of every
    :class:`Text` below it by ``scale``.

    A span set at a size of its own keeps its ratio to the text around it.
    A math fragment carries no size and follows its equation. Invalidates the
    bbox cache of the text's tree.
    """
    stack: list[Element] = [text]
    while stack:
        node = stack.pop()
        if isinstance(node, Text):
            if node.fontsize is not None:
                node.fontsize *= scale
            node.line_gap *= scale
        stack.extend(node.children)
    text._invalidate_tree()


# The file name a ``python mate`` block is compiled under, ending with the
# line of the deck file the block opens on.
_PYTHON_BLOCK_NAME = "<python mate block, line "


def python_block_line(frame: traceback.FrameSummary) -> int | None:
    """Return the line of the deck file a traceback ``frame`` runs, or
    ``None`` for a frame outside the code of a ``python mate`` block."""
    if not frame.filename.startswith(_PYTHON_BLOCK_NAME):
        return None
    return int(frame.filename[len(_PYTHON_BLOCK_NAME) : -1]) + frame.lineno


class PresentationTemplateBase:
    """Base for presentation templates: the layout, content methods, and reveal
    machinery a concrete ``PresentationTemplate`` subclass builds on."""

    # The ``#>`` directive properties this class acts on, each with a one-line
    # description. A template declares the ones its ``on_directive`` reads;
    # ``mate --info`` lists the declarations of the whole template stack.
    directive_properties: dict[str, str] = {
        "cover": "render a cover slide when true",
        "title": "the cover title",
        "subtitle": "the line that accompanies the cover title",
        "author": "the author line of the cover",
        "date": "the date line of the cover",
        "logos": "image files for the cover, one path or a list of them",
    }

    # The methods a ``> name : args`` deck line can call, each with a one-line
    # description. A template declares the ones it adds; ``mate --info`` lists
    # the declarations of the whole template stack.
    commands: dict[str, str] = {
        "add": "add an element, floating or stacked in a region",
        "add_element": "the long form of 'add'",
        "add_text": "add a text with the options of a Text",
        "add_image": "add an image, sized against its region",
        "add_video": "add a video, sized against its region",
        "add_mate_figure": "embed the drawing of a figure file",
        "add_table": "add a table from a list of rows",
        "vspace": "add vertical space, in cm",
        "add_vspace": "the long form of 'vspace'",
        "grid": "split a region into named cells",
        "create_grid": "the long form of 'grid'",
        "region": "make a region the active one",
        "set_active_region": "the long form of 'region'",
        "pause": "open a reveal step: what follows shows on a later page",
        "modify": "change properties of an element from this reveal step on",
        "animate": "a 'modify' whose change plays",
        "reveal": "show the elements of an id from this reveal step on",
        "hide": "hide the elements of an id from this reveal step on",
        "mask_image": "show a window of an image from this reveal step on",
        "unmask_image": "show a masked image whole again",
        "draw_layout": "outline the regions of the layout, for debugging",
        "adjust_slide_count": "add a delta to the slide counter",
    }

    # The bundled font families this class uses. A template declares its own;
    # Typst is given the declarations of the whole template stack.
    fonts: list[str] = []

    # --- Internals ----------------------------------------------------------
    def __init__(self) -> None:
        self.bullet_symbols: dict[str, BulletSymbolBuilder] = dict(
            _BUILTIN_BULLET_SYMBOLS
        )
        self._cap_height_cache: dict[tuple, float] = {}
        self.content_indent: float = 0.0
        # The nesting level of the list being rendered: 0 outside a list, 1
        # for the items of a top-level list.
        self.list_level: int = 0
        self._fragment_region: str | None = None
        self._region_override: Region | None = None
        self._overwrites: list[tuple[Group, list[Element], str, int]] = []
        self._alternates: list[tuple[VSpace, list[list[Element]], float]] = []
        self._alternate_slots: list[tuple[str, Region, list[Element]]] = []
        # Each deferred edit: its targets, its update, its reveal step, its
        # timing when it animates, the call as an error message names it, and
        # the line of the deck file it comes from, when a block made it.
        self._modifies: list[
            tuple[list[Element], Update, int, AnimationTiming | None, str, int | None]
        ] = []
        # The line of the deck file the block being built opens on.
        self._block_line: int | None = None
        start_deck_namespace(self)

        self._run_template_hook("setup")
        frontmatter = getattr(self, "_frontmatter", None)
        if frontmatter is not None:
            config.apply_overrides(frontmatter.config)
            config.colors.set_multiple(frontmatter.colors)
        self.layout: Layout = self.build_layout()
        self._run_template_hook("setup_layout")

    def _run_template_hook(self, name: str) -> None:
        """Call the ``name`` hook of every class in the MRO, base-ward first.

        Each class contributes the definition in its own ``__dict__``, so a
        template listed earlier in ``config.templates`` runs last and the
        values it writes are the ones that stand.
        """
        for klass in reversed(type(self).__mro__):
            hook = klass.__dict__.get(name)
            if hook is not None:
                hook(self)

    def setup(self) -> None:
        """Declare this template's colors, config knobs and bullet symbols.

        Runs before the deck's front matter, which overrides any key it also
        sets.
        """

    def setup_layout(self) -> None:
        """Add regions to the layout, or adjust the ones :meth:`build_layout` made.

        Runs on the layout built from the resolved configuration.
        """

    def build_layout(self) -> Layout:
        """Return the presentation's region layout."""
        layout = Layout()

        left_margin = 0.7
        right_margin = 0.7

        title = layout.add(
            "title",
            Region.create_top(2, anchor="center-left").adjust_borders(
                left=-left_margin, right=-right_margin
            ),
        )
        footer = layout.add(
            "footer",
            Region.create_bottom(0.5, anchor="bottom-center").adjust_borders(
                left=-left_margin, right=-right_margin
            ),
        )
        left = layout.add(
            "left_margin", Region.create_left(left_margin, anchor="center")
        )
        right = layout.add(
            "right_margin", Region.create_right(right_margin, anchor="center")
        )

        layout.add(
            "content",
            Region.create_inner(
                left=left,
                right=right,
                top=title,
                bottom=footer,
                anchor=config.get("region.content.anchor"),
                arrange_gap=config.get("region.content.arrange_gap"),
            ),
        )

        layout.add("full", Region.create_full(anchor="top-center"))

        m = config.get("region.full_with_margins.margins")
        layout.add(
            "full_with_margins",
            Region.create_full(anchor="center").adjust_borders(
                left=-m, right=-m, top=-m, bottom=-m
            ),
        )

        layout.set_default_active(config.get("region.default"))
        return layout

    def create_grid(
        self,
        template: list[list[str]],
        region: str = "active",
        *,
        hgap: float = 0.0,
        vgap: float = 0.0,
        width_ratios: list[float] | None = None,
        height_ratios: list[float] | None = None,
        anchors: dict[str, Anchor] | None = None,
    ) -> dict[str, Region]:
        """Split a region into a grid and register each cell in the layout.

        ``region`` is the region to split. The ``template`` array, gaps, and
        ratios are forwarded to :meth:`Region.grid`: cells sharing a label
        merge into one sub-region. Each sub-region is attached to the layout
        under its label, so it can later be reached by name (including as the
        ``"active"`` target via :meth:`Layout.set_active`). ``anchors`` maps a
        cell label to the anchor its content sits at, so e.g. a cell holding a
        lone image can be centered. Returns the ``label -> Region`` mapping.
        """
        target_region = self.layout.get(region)
        subregions = target_region.grid(
            template,
            hgap=hgap,
            vgap=vgap,
            width_ratios=width_ratios,
            height_ratios=height_ratios,
        )
        for label, sub in subregions.items():
            if anchors is not None and label in anchors:
                sub.set_anchor(anchors[label])
            self.layout.add(label, sub)
        return subregions

    def set_active_region(self, name: str, anchor: Anchor | None = None) -> Region:
        """Make ``name`` the layout's active region and return it.

        ``anchor``, when given, overrides the region's anchor; the override is
        undone when the next slide opens.
        """
        region = self.layout.set_active(name)
        if anchor is not None:
            region.set_anchor(anchor)
        return region

    def background(self) -> Element | None:
        """Return the slide background element, or ``None`` for no background.

        A subclass overrides this to return a positioned ``Element`` (e.g. a
        full-slide ``Rectangle``). It is called when the slide closes, before
        the regions are arranged: the state a command of the slide set is
        there to read. The element becomes the first root of the slide's
        first reveal step and appears on every page. Its ``z_order`` defaults
        to ``-inf``, behind all other content; a ``z_order`` of its own sorts
        it among the slide's elements. The same element may be returned for
        several slides: a slide root takes no parent, and each slide draws
        it.
        """
        return None

    def on_slide_start(self) -> None:
        """Prepare the slide that just opened.

        Runs for every slide, a cover and a slide a template builds itself
        included, once the slide is the current one, its number is set and the
        active region and every region's anchor are back to their defaults,
        before any content is added. A deck slide receives its title after
        this hook. The place to reset per-slide state and to give the regions
        the geometry the slide's content is laid out in. Every template of
        the stack runs its own definition, as for :meth:`setup`.
        """

    def on_slide_arranged(self) -> None:
        """Finish the slide whose regions were just arranged.

        Runs for every slide, a cover and a slide a template builds itself
        included, when the slide closes: every region is arranged, so each
        element's position and size can be read. An element added from here
        carries its own position (no region stacks it) and is placed on the
        slide's first reveal step, where the footer sits: it shows on every
        page of the slide, drawn in ``z_order`` among the other elements.
        Every template of the stack runs its own definition, as for
        :meth:`setup`.
        """

    def draw_layout(
        self, regions: list[str] | None = None, stroke_width: float = 0.03
    ) -> Group:
        """Add a debug overlay of the layout: one outline per region, labelled.

        ``regions`` selects which to draw by name; ``None`` draws every region.
        """
        colors = ("red", "orange", "yellow", "green", "aqua", "blue", "purple")
        group = layout_to_group(
            self.layout, regions, fill_opacity=0, stroke_width=stroke_width
        )
        for sub_group, color in zip(group.children, cycle(colors)):
            rect, label = sub_group.children
            rect.set_stroke_color(color)
            label.set_fill_color(color)
        self.current_slide.add(group)
        return group

    def add_parsed_slide(self, parsed: ParsedSlide) -> None:
        """Render a :class:`~mate.parser.ir.ParsedSlide` onto the current slide.

        Serializes the slide's title/subtitle and each body block back to
        Markdown text and dispatches every block to the matching ``add_*``
        method. A block type without a handler raises
        :class:`NotImplementedError`, so a subclass can supply its own.
        """
        slide = self.current_slide
        if parsed.title is not None:
            slide.title = inlines_to_markdown(parsed.title)
        if parsed.subtitle is not None:
            slide.subtitle = inlines_to_markdown(parsed.subtitle)
        if parsed.title is not None or parsed.subtitle is not None:
            slide.title_group = self.add_title()

        for block in parsed.blocks:
            self.dispatch_block(block)

    def dispatch_block(self, block: Block) -> None:
        """Render one parsed block via its matching ``add_*`` handler.

        Drives both top-level slide content and the blocks of a list item, so
        a list item carries the full block vocabulary (paragraphs, math, method
        calls, nested lists). An exception leaves with ``deck_line`` set to
        the line of the deck file it comes from: the line the innermost block
        opens on, or the failing line of a ``python mate`` block.
        """
        self._block_line = block.line
        try:
            self._dispatch(block)
        except Exception as exc:
            if not hasattr(exc, "deck_line"):
                exc.deck_line = block.line
            raise

    def _dispatch(self, block: Block) -> None:
        """Call the ``add_*`` handler matching ``block``."""
        match block:
            case Paragraph(inlines):
                self.add_paragraph(inlines_to_markdown(inlines))
            case Heading(level, inlines):
                self.add_heading(level, inlines_to_markdown(inlines))
            case MathBlock(raw):
                self.add_math_block(raw)
            case BulletList():
                self.add_bullet_list(block)
            case OrderedList():
                self.add_ordered_list(block)
            case MethodCall(name, args):
                self.run_method_call(name, args)
            case FencedBlock(name, args, blocks):
                method = getattr(self, f"add_{name}", None)
                if method is None:
                    raise ValueError(
                        f"unknown fenced block 'markdown {name.replace('_', ' ')}': "
                        f"no 'add_{name}' method on the presentation"
                    )
                method(blocks, args)
            case PythonBlock(source):
                self._run_python(source, block.line)
            case CodeBlock(language, options, source):
                self.add_code(source, language=language, options=options)
            case TableBlock(options, source):
                self.add_table(source, options=options)

    def add_fragment(self, blocks: list[Block], args: str) -> None:
        """Render a ``markdown fragment`` body, pushing its properties onto it.

        ``args`` is the fence's verbatim property text. ``region``, ``floating``,
        ``pos`` and ``anchor`` set placement; every other property is applied to
        each root the body produced by calling its ``set_<prop>`` method (or bare
        ``<prop>``) when one exists, and ignored otherwise.

        ``region`` is an ambient region honored by every content method while the
        body renders. With ``floating=True`` the produced roots are not added to
        the region: they keep their own reveal steps and are stacked with their
        ``anchor`` point at ``pos`` (the region's ``anchor`` point when ``pos`` is
        omitted), with ``region`` supplying the wrap width for the body. Setting
        ``pos`` or ``anchor`` without it raises :class:`ValueError`.
        """
        props = eval_props(args)
        region = props.pop("region", None)
        floating = props.pop("floating", False)
        pos = props.pop("pos", None)
        anchor = props.pop("anchor", None)
        check_placement_options("fragment", floating, {"pos": pos, "anchor": anchor})

        before = {id(el) for el in self._root_elements()}
        if floating:
            geometry = self.resolve_region(region or "active")
            cluster_anchor = anchor or geometry.anchor
            temp = Region(
                geometry.center, geometry.width, geometry.height, anchor=cluster_anchor
            )
            previous_override = self._region_override
            self._region_override = temp
            for block in blocks:
                self.dispatch_block(block)
            self._region_override = previous_override
        else:
            previous_region = self._fragment_region
            if region is not None:
                self._fragment_region = region
            for block in blocks:
                self.dispatch_block(block)
            self._fragment_region = previous_region

        new_roots = [el for el in self._root_elements() if id(el) not in before]
        for el in new_roots:
            for prop, value in props.items():
                method = el.resolve_prop(prop)
                if callable(method):
                    method(value)

        if floating:
            place = Vec(pos) if pos is not None else temp.get_anchor_point(cluster_anchor)
            arrange(temp.elements, place, cluster_anchor, gap=temp.arrange_gap)

    def _root_elements(self) -> list[Element]:
        """Return every root element added to the current slide so far."""
        return [el for step in self.current_slide.steps for el in step]

    def add_overwrite(self, blocks: list[Block], args: str) -> None:
        """Render a body inside the bbox of every element carrying an id.

        ``args`` is ``<id>[, anchor=...]``. The body is laid out at the original
        region's width and anchored within the union bbox of the id's elements
        (computed after arrange), which it replaces from its reveal step onward,
        in their place in the draw order, without moving the surrounding
        content. What a ``> pause`` in the body puts on a later step holds its
        space and shows from that step. ``anchor`` defaults to the
        original region's anchor and sets both the body's stacking and placement.
        """
        target_id, anchor = eval_call(args, lambda id, anchor=None: (id, anchor))
        try:
            targets = id_registry.get(target_id)
        except KeyError:
            raise ValueError(f"overwrite: no element with id {target_id!r}") from None
        try:
            region = self._region_of(targets[0])
        except ValueError:
            raise ValueError(
                f"overwrite: id {target_id!r} is not a top-level element; "
                "overwrite targets a whole block (e.g. one tagged with "
                "'markdown fragment : id=...'), not an inline span"
            ) from None
        anchor = anchor or region.anchor

        temp = Region(region.center, region.width, region.height, anchor=anchor)
        before = {id(el) for el in self._root_elements()}
        step = len(self.current_slide.steps) - 1
        self._region_override = temp
        for block in blocks:
            self.dispatch_block(block)
        self._region_override = None

        body = []
        for body_step, elements in enumerate(self.current_slide.steps):
            for el in [el for el in elements if id(el) not in before]:
                elements.remove(el)
                body.append(el)
                if body_step > step:
                    self.current_slide.reveals.append((body_step, el))
        temp.arrange()
        self._overwrites.append((Group(children=body), targets, anchor, step))

    def add_alternate(self, blocks: list[Block], args: str) -> None:
        """Render a ``markdown alternate`` body as a sequence of variants in one slot.

        ``> alt`` lines split the body into variants; each variant replaces the
        previous in place when it appears, so only one is visible per reveal
        step. A ``> pause`` inside a variant reveals its content cumulatively
        before the next variant takes over. The slot reserves the height of the
        tallest variant, so content below the block never moves between pages.
        ``args`` may carry ``region=<name>`` to target a region other than the
        active one.
        """
        props = eval_props(args)
        target = self.resolve_region(props.pop("region", "active"))
        if props:
            raise ValueError(
                f"alternate: unknown option {', '.join(map(repr, props))}; "
                "the only option is region"
            )

        variants: list[list[Block]] = [[]]
        for block in blocks:
            if isinstance(block, MethodCall) and block.name == "alt":
                variants.append([])
            else:
                variants[-1].append(block)

        variant_elements: list[list[Element]] = []
        heights: list[float] = []
        for i, variant in enumerate(variants):
            before = {id(el) for el in self._root_elements()}
            temp = Region(
                target.center, target.width, target.height, anchor=target.anchor
            )
            self._region_override = temp
            for block in variant:
                self.dispatch_block(block)
            self._region_override = None
            temp.arrange()

            els = [el for el in self._root_elements() if id(el) not in before]
            variant_elements.append(els)
            heights.append(union_bbox(els)[3])
            if i < len(variants) - 1:
                self.pause()
                step = len(self.current_slide.steps) - 1
                for el in els:
                    self.current_slide.replaced.append((step, el))

        # A VSpace is a spacer, so arrange drops the gap on both sides of it.
        # Pad the reserved height with the region gap (above only when content
        # precedes the block) and offset the variants down by it, so the slot
        # flows like a normal block between its neighbours.
        gap = target.arrange_gap
        gap_above = gap if target.elements else 0.0
        vspace = VSpace(max(heights) + gap_above + gap)
        target.add(vspace)
        self._alternates.append((vspace, variant_elements, gap_above))
        # The spacer carries the slot's height into the region; the width
        # check measures the variants themselves.
        name = next(
            (n for n, r in self.layout.regions.items() if r is target), None
        )
        if name is not None:
            self._alternate_slots += [(name, target, els) for els in variant_elements]

    def _region_of(self, el: Element) -> Region:
        """Return the layout region whose stack contains ``el``."""
        for region in self.layout.regions.values():
            if el in region.elements:
                return region
        raise ValueError(f"{el!r} is not a top-level element of any region")

    def _resolve_overwrites(self) -> None:
        """Place each overwrite body in its target bbox, in the place of what
        it replaces.

        A body replaces its targets and every earlier overwrite body sharing a
        target with it. It stands in for the latest of those bodies, or for
        its first target when there is none, and the others are dropped. Runs
        after regions are arranged, so the targets' positions are baked.
        """
        slide = self.current_slide
        gone: set[int] = set()
        for i, (group, targets, anchor, step) in enumerate(self._overwrites):
            group.set_anchor(anchor)
            group.move_to(bbox_anchor_point(union_bbox(targets), anchor))
            target_ids = {id(target) for target in targets}
            bodies = [
                earlier
                for earlier, earlier_targets, _, _ in self._overwrites[:i]
                if any(id(target) in target_ids for target in earlier_targets)
            ]
            place = bodies[-1] if bodies else targets[0]
            slide.stand_ins.append((step, place, group))
            gone.add(id(place))
            for el in [*targets, *bodies]:
                if id(el) not in gone:
                    slide.replaced.append((step, el))
                    gone.add(id(el))
        self._overwrites = []

    def _resolve_alternates(self) -> None:
        """Stack each alternate's variants onto its reserved slot.

        Runs after regions are arranged, so the slot spacer's position is baked.
        Every variant is top-aligned to the slot, overlaying the others so they
        share one spot across reveal steps.
        """
        for vspace, variants, gap_above in self._alternates:
            _, scy, _, sh = vspace.get_bbox()
            slot_top = scy + sh / 2 - gap_above
            for els in variants:
                _, cy, _, h = union_bbox(els)
                delta_y = slot_top - (cy + h / 2)
                for el in els:
                    el.shift((0, delta_y))
        self._alternates = []
        self._alternate_slots = []

    def resolve_region(self, region: str) -> Region:
        """Resolve a region name, honoring an active region override.

        An ``overwrite`` body renders into a temporary region override; otherwise
        a call leaving ``region`` at its ``"active"`` default lands in the
        fragment region while a ``markdown fragment`` body renders. An explicit
        region name wins over the fragment region.
        """
        if self._region_override is not None:
            return self._region_override
        if region == "active" and self._fragment_region is not None:
            region = self._fragment_region
        return self.layout.get(region)

    def _run_python(self, source: str, line: int) -> None:
        """Run a ``python mate`` block's ``source`` in the deck's namespace.

        The namespace exposes the public ``mate`` API plus ``self`` (this
        presentation) and persists across blocks; definitions and imports from
        one block are visible to later ones and to every expression the deck
        evaluates after it (command arguments, fence options, span
        properties). ``line`` is the line of the deck
        file the block opens on. A syntax error raises naming the block, and
        every exception leaves with ``deck_line`` set to the innermost line
        of a ``python mate`` block it passes through.
        """
        try:
            code = compile(source, f"{_PYTHON_BLOCK_NAME}{line}>", "exec")
        except SyntaxError as exc:
            error = ValueError(f"syntax error in a 'python mate' block: {exc.msg}")
            error.deck_line = line + (exc.lineno or 0)
            raise error from None
        try:
            exec(code, deck_namespace())
        except Exception as exc:
            exc.deck_line = [
                deck_line
                for frame in traceback.extract_tb(exc.__traceback__)
                if (deck_line := python_block_line(frame)) is not None
            ][-1]
            raise

    def run_method_call(self, name: str, args: str) -> None:
        """Invoke the method ``name`` with ``args`` evaluated as Python.

        ``args`` is the verbatim argument text of a ``> name : args``
        blockquote, spliced into a ``name(args)`` call and evaluated with the
        bound method in scope, so it may carry positional and keyword
        arguments (``grid``, ``add_vspace``, ...). ``> alt`` is a variant
        separator reserved for ``markdown alternate`` bodies; reaching it here
        means it was used outside one. A ``name`` no class of the template
        stack declares in its ``commands`` raises :class:`ValueError` naming
        it and listing the declared ones.
        """
        if name == "alt":
            raise ValueError(
                "'> alt' is only valid as a variant separator inside a "
                "'markdown alternate' block"
            )
        command = f"> {name.replace('_', ' ')}"
        declared = self._declared_commands()
        if name not in declared:
            loaded = ", ".join(config.templates) or "none"
            hint = (
                " A paragraph on the line right below a blockquote joins it: "
                "leave a blank line between them."
                if len(name.split("_")) > 3
                else ""
            )
            raise ValueError(
                f"'{command}' is not a command of the loaded templates (loaded "
                f"templates: {loaded}). Declared commands: "
                f"{', '.join(key.replace('_', ' ') for key in declared)}.{hint}"
            )
        method = getattr(self, name)
        try:
            eval_call(args, method)
        except TypeError as exc:
            if "unexpected keyword argument" not in str(exc):
                raise
            raise ValueError(
                f"'{command}': {exc}. A constructor takes the style fields "
                "(fill_color, stroke_color, stroke_width, ...) and the placement "
                "fields (pos, anchor, align, id, z_order); color, rotate, shift "
                "and scale are applied after construction, as a span property, "
                "a '> modify' property or a method call."
            ) from None

    @classmethod
    def _declared_commands(cls) -> dict[str, str]:
        """Return the ``commands`` of every class in the MRO, merged base-ward
        first: an earlier-listed template's description stands."""
        declared: dict[str, str] = {}
        for klass in reversed(cls.__mro__):
            declared.update(klass.__dict__.get("commands", {}))
        return declared

    @classmethod
    def _declared_directive_properties(cls) -> dict[str, str]:
        """Return the ``directive_properties`` of every class in the MRO, merged
        base-ward first: an earlier-listed template's description stands."""
        declared: dict[str, str] = {}
        for klass in reversed(cls.__mro__):
            declared.update(klass.__dict__.get("directive_properties", {}))
        return declared

    @classmethod
    def _declared_fonts(cls) -> list[str]:
        """Return the ``fonts`` of every class in the MRO, each family once."""
        declared: dict[str, None] = {}
        for klass in cls.__mro__:
            declared.update(dict.fromkeys(klass.__dict__.get("fonts", [])))
        return list(declared)

    def run_directive(self, directive: Directive) -> None:
        """Hand a ``#>`` directive to :meth:`on_directive` after checking its
        properties.

        A property no class of the template stack declares in its
        ``directive_properties`` raises :class:`ValueError` naming it and
        listing the declared ones. An exception leaves with ``deck_line`` set
        to the line of the deck file the directive's marker opens on.
        """
        try:
            declared = self._declared_directive_properties()
            for key in directive.props:
                if key not in declared:
                    loaded = ", ".join(config.templates) or "none"
                    raise ValueError(
                        f"{key!r} is not a '#>' directive property of the loaded "
                        f"templates (loaded templates: {loaded}). Declared "
                        f"properties: {', '.join(declared)}."
                    )
            self.on_directive(directive)
        except Exception as exc:
            if not hasattr(exc, "deck_line"):
                exc.deck_line = directive.line
            raise

    # --- Content ------------------------------------------------------------
    def add_paragraph(self, text: str) -> Text:
        """Render a paragraph of Markdown ``text`` into the active region."""
        return self.add_text(text)

    def add_math_block(self, raw: str) -> Text:
        """Render a display equation from its Markdown math body ``raw``."""
        return self.add_text(
            f"$$ {raw} $$",
            align=config.get("math.align"),
            font=config.get("math.font"),
            fontsize=config.get("math.fontsize"),
            weight=config.get("math.fontweight"),
            fill_color=config.get("math.color"),
        )

    def add_heading(self, level: int, text: str) -> Text:
        """Render an in-body heading of the given ``level`` into the active region.

        The `#`/`##` that open a slide are its title and subtitle; an in-body
        heading runs from level 3 (`###`) and reads the ``h<level>`` role.
        A level past 6 uses ``h6``.
        """
        role = f"h{min(max(level, 3), 6)}"
        return self.add_text(
            text,
            font=config.get(f"{role}.font"),
            fontsize=config.get(f"{role}.fontsize"),
            weight=config.get(f"{role}.fontweight"),
            fill_color=config.get(f"{role}.color"),
        )

    def add_bullet_list(self, block: BulletList) -> None:
        """Render a bullet list, one item per :meth:`add_list_item` call.

        The nesting level rises by one for the list's items and drops back
        after them. A nested sub-list reached through an item's blocks picks
        the next level's bullet.
        """
        self.list_level += 1
        for item in block.items:
            self.add_list_item(item)
        self.list_level -= 1

    def bullet_for_level(self, level: int) -> str:
        """Return the bullet symbol for a 1-based nesting ``level``.

        Reads ``list.bullet.symbols``; a level past the last entry reuses it.
        """
        bullets = config.get("list.bullet.symbols")
        return bullets[min(level, len(bullets)) - 1]

    def add_list_item(
        self,
        item: ListItem,
        *,
        symbol: str | Drawable | None = None,
        spacing: float | None = None,
    ) -> None:
        """Render every block of one list item.

        The first block carries the bullet (:meth:`add_bullet_item`); the rest
        are dispatched as ordinary content while the ambient content indent is
        raised to the item's text column, so continuation paragraphs, images,
        method calls (``> pause``, ``> add image``) and nested sub-lists all land
        under the item text and reveal in document order. ``symbol`` is a key
        of ``bullet_symbols`` or a :class:`~mate.core.drawable.Drawable`,
        the bullet of the current :attr:`list_level` when omitted; ``spacing``
        is the gap between symbol and text, ``list.bullet.gap`` when omitted.
        """
        symbol = self.bullet_for_level(self.list_level) if symbol is None else symbol
        spacing = config.get("list.bullet.gap") if spacing is None else spacing

        first, *rest = item.blocks
        self.add_bullet_item(
            inlines_to_markdown(first.inlines), symbol=symbol, spacing=spacing
        )

        _, bullet_width = self.make_bullet(symbol, config.get("text.color"))
        outer_indent = self.content_indent
        self.content_indent = outer_indent + bullet_width + spacing
        for block in rest:
            self.dispatch_block(block)
        self.content_indent = outer_indent

    def add_bullet_item(
        self,
        text: str,
        *,
        symbol: str | Drawable | None = None,
        spacing: float | None = None,
        region: str = "active",
        color: str | None = None,
        **text_kwargs,
    ) -> Group:
        """Add one bullet item (symbol plus ``text``) to a region and the slide.

        ``symbol`` is a built-in name (a key of ``bullet_symbols``) or a
        :class:`~mate.core.drawable.Drawable`; its longest dimension is scaled
        to the cap height of ``"A"`` in the body font. ``spacing`` is the gap
        between symbol and text. The text wraps within the region's remaining
        width and hangs-indents under itself; the symbol is centered on the
        first text line. Remaining keyword arguments are forwarded to
        :class:`Text`: the wrapped lines are spaced by ``line_gap``, the
        ``text.line_gap`` config value when not passed. The item is a single :class:`Group`, so the region's
        :meth:`~mate.composition.layout.Region.arrange` stacks whole items with
        its own gap, independent of blank lines in the source.
        """
        target_region = self.resolve_region(region)
        if symbol is None:
            symbol = self.bullet_for_level(self.list_level or 1)
        spacing = config.get("list.bullet.gap") if spacing is None else spacing
        color = config.get("text.color") if color is None else color

        indent = self.content_indent
        cap_height = self.cap_height()
        bullet, bullet_width = self.make_bullet(symbol, color)

        text_x = bullet_width + spacing
        text_kwargs.setdefault("max_width", target_region.width - indent - text_x)
        body = Text(text, pos=(text_x, 0), anchor="top-left", **text_kwargs)

        bullet.set_anchor("center")
        bullet.move_to((bullet_width / 2, -cap_height / 2))

        item = Group()
        item.add(bullet)
        item.add(body)
        item.indent = indent
        self.current_slide.add(item)
        target_region.add(item)
        return item

    def make_bullet(self, symbol: str | Drawable, color: str) -> tuple[Drawable, float]:
        """Return the bullet of a list item and its width in cm.

        ``symbol`` is a key of ``bullet_symbols`` or a
        :class:`~mate.core.drawable.Drawable`, filled in ``color``. Its
        longest dimension is the cap height of the body font times
        ``list.bullet.scale``; a :class:`Text` symbol keeps its own size.
        The bullet is returned unplaced.
        """
        size = self.cap_height() * config.get("list.bullet.scale")
        bullet = self._make_bullet_symbol(symbol, size, color)
        return bullet, bullet.get_width()

    def cap_height(self) -> float:
        """Return the cap height of the body font in cm.

        The height of an ``"A"`` set in ``text.font`` at ``text.fontsize`` and
        ``text.fontweight``, which is the measured height of one line of body
        text. The font is measured once per font, size and weight.
        """
        key = (
            config.get("text.font"),
            config.get("text.fontsize"),
            config.get("text.fontweight"),
        )
        height = self._cap_height_cache.get(key)
        if height is None:
            probe = Text("A", font=key[0], fontsize=key[1], weight=key[2])
            measure_all([probe])
            height = probe.get_height()
            self._cap_height_cache[key] = height
        return height

    def _make_bullet_symbol(
        self, symbol: str | Drawable, size: float, color: str
    ) -> Drawable:
        """Build a bullet whose longest dimension equals ``size``.

        ``symbol`` is a key of ``bullet_symbols`` or a :class:`Drawable`: a
        copy of it, filled in ``color``, scaled to ``size`` unless it is a
        :class:`Text`, which keeps its own size (a numbered marker reads at the
        body size).
        """
        if isinstance(symbol, Drawable):
            shape = symbol.copy()
            if not isinstance(shape, Text):
                self._scale_to_longest(shape, size)
            shape.set_fill_color(color)
            return shape

        builder = self.bullet_symbols.get(symbol)
        if builder is None:
            names = ", ".join(map(repr, self.bullet_symbols))
            raise ValueError(
                f"{symbol!r} is not a bullet symbol. Use one of {names}, "
                "or a Drawable."
            )
        return builder(size, color)

    @staticmethod
    def _scale_to_longest(shape: Drawable, size: float) -> Drawable:
        """Scale ``shape`` in place so its longest bbox dimension equals ``size``."""
        factor = size / max(shape.get_width(), shape.get_height())
        match shape:
            case Circle():
                shape.set_radius(shape.get_radius() * factor)
            case Rectangle() | Ellipse():
                shape.set_width(shape.get_width() * factor)
                shape.set_height(shape.get_height() * factor)
            case Line():
                shape.set_start(shape.get_start() * factor)
                shape.set_end(shape.get_end() * factor)
        return shape

    def add_ordered_list(self, block: OrderedList) -> None:
        """Render a numbered list, one item per :meth:`add_list_item` call.

        An item's marker is its number and a period, set in the body font and
        counted from the list's start number. The nesting level rises for the
        items and drops back after them, as for a bullet list.
        """
        self.list_level += 1
        for number, item in enumerate(block.items, start=block.start):
            self.add_list_item(item, symbol=Text(f"{number}."))
        self.list_level -= 1

    def add_title(self) -> Group:
        """Build the current slide's title."""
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
            )
            title_region.add(title)
            members.add(title)
            slide.title_text = title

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

    def check_first_line(self, operation: str) -> None:
        """Raise when the current slide holds anything besides its title.

        ``operation`` opens the message with the command's spelling
        (``"tone"``). A command that changes what content is built from (the
        geometry of a region, a color a text takes when it is added) is the
        first line of its slide and calls this before the change. The title
        is the slide's ``title_group``. Raises :class:`ValueError`.
        """
        slide = self.current_slide
        if any(root is not slide.title_group for step in slide.steps for root in step):
            raise ValueError(
                f"'> {operation}' goes on the first line of the slide, before "
                "its content"
            )

    def rebuild_title(self) -> Group:
        """Build the current slide's title again and return its group.

        For a command on the slide's first line that changes what the title
        is built from: the width of its region, a color, a font size. The
        slide holds its title alone (see :meth:`check_first_line`): the
        slide's ``title_group`` leaves the slide, the ``title`` region is
        emptied, the group's members leave any other region that stacks them,
        the reveal steps the title's ``||`` markers opened close, and
        :meth:`add_title` runs on the state the command set.
        """
        slide = self.current_slide
        for name, region in self.layout.regions.items():
            if name == "title":
                region.remove_all()
                continue
            for member in slide.title_group.children:
                if member in region.elements:
                    region.remove(member)
        slide.steps = [[]]
        slide.reveals = []
        slide.title_text = None
        slide.title_group = self.add_title()
        return slide.title_group

    def _fit_title(self) -> None:
        """Shrink the slide's title when the stack of the ``title`` region
        is taller than the region, and arrange the region again.

        Runs after the regions are arranged, on the boxes that pass measured.
        The title is the slide's ``title_text``, or the first :class:`Text`
        of the stack on a slide that names none. It takes the scale
        :meth:`fit_text_height` finds, down to ``title.fit_min_scale``; every
        other element of the stack and the gaps keep their size.
        """
        region = self.layout.regions.get("title")
        if region is None:
            return
        title = self.current_slide.title_text
        if title is None:
            title = next((el for el in region.elements if isinstance(el, Text)), None)
        if title is None or not any(el is title for el in region.elements):
            return
        room = region.height - (union_bbox(region.elements)[3] - title.get_height())
        if self.fit_text_height([title], room) < 1.0:
            region.arrange()

    def fit_text_height(
        self, texts: list[Text], height: float, min_scale: float | None = None
    ) -> float:
        """Shrink ``texts`` by one common scale until their heights add up to
        ``height`` cm or less, and return the scale.

        ``texts`` are stacked or free; ``height`` is the room their heights
        share, less the gaps and any other element set between them. Texts
        that fit are left alone and the scale is ``1.0``, at the cost of no
        query when their boxes are measured. Otherwise the scales from
        ``0.95`` down to ``min_scale`` in steps of ``0.05`` are measured in
        one pass, each text wrapping again at its own ``max_width``, and the
        largest that fits is applied: the font size and the line gap of each
        text, and of every span inside it, are multiplied by it. When none
        fits the texts take ``min_scale`` and stay taller than ``height``.
        ``min_scale`` defaults to the ``title.fit_min_scale`` config value.

        The texts keep their position: a region holding them is arranged
        again by the caller, and a free text is placed after the call.
        """
        if min_scale is None:
            min_scale = config.get("title.fit_min_scale")
        if not 0 < min_scale <= 1:
            raise ValueError(
                f"the smallest scale of a text fit (title.fit_min_scale) is "
                f"above 0 and at most 1, got {min_scale!r}"
            )
        measure_all(text for text in texts if text._bbox is None)
        if sum(text.get_height() for text in texts) <= height + _FIT_TOLERANCE:
            return 1.0

        scales = [
            percent / 100 for percent in range(95, 0, -5) if percent / 100 > min_scale
        ] + [min_scale]
        trials = []
        for scale in scales:
            copies = [text.copy() for text in texts]
            for copy in copies:
                _scale_text_size(copy, scale)
            trials.append(copies)
        measure_all(copy for copies in trials for copy in copies)
        fitting = (
            scale
            for scale, copies in zip(scales, trials)
            if sum(copy.get_height() for copy in copies) <= height + _FIT_TOLERANCE
        )
        scale = next(fitting, min_scale)
        for text in texts:
            _scale_text_size(text, scale)
        return scale

    def on_directive(self, directive: Directive) -> None:
        """Handle an off-slide ``#>`` directive, fired at its position in the deck.

        Receives the whole :class:`Directive` and decides what to do with its
        properties. The default renders a cover slide when the ``cover`` property
        is truthy (``> cover: True``): it takes ``title`` from the properties and
        hands the rest to :meth:`add_cover` as text, a list or tuple as a list of
        texts. A template overrides this to act on any property (switch theme,
        set a running heading, change the background, ...); it owns its own
        slide via :meth:`new_slide`/:meth:`end_slide`.
        """
        props = dict(directive.props)
        if not props.pop("cover", False):
            return
        title = props.pop("title", None)
        if title is None:
            raise ValueError(
                "a '#>' directive with 'cover: True' needs a 'title:' property"
            )
        # Directive values are read as Python literals; a cover's lines are text.
        cover_props = {
            key: [str(item) for item in value]
            if isinstance(value, (list, tuple))
            else str(value)
            for key, value in props.items()
        }
        self.new_slide(is_cover=True)
        self.add_cover(str(title), **cover_props)
        self.end_slide()

    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Render a cover page from a ``title`` and generic directive properties.

        Stacks ``title`` and any of ``subtitle``, ``author`` and ``date`` found
        in ``props`` as text in the ``full_with_margins`` region, and places
        ``logos`` with :meth:`cover_logos` in that region; other properties are
        ignored. A list for ``subtitle``, ``author`` or ``date`` sets one line
        per item. A template overrides this to change the layout.
        """
        region = self.layout.get("full_with_margins").set_anchor("center-left")
        members = Group()

        logos = props.get("logos")
        if logos is not None:
            for logo in self.cover_logos(logos, region):
                members.add(logo)

        title_el = Text(
            title,
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            fill_color=config.get("cover.title.color"),
            max_width=region.width,
        )
        region.add(title_el)
        members.add(title_el)

        def add_lines(key: str, role: str, max_width: float | None = None) -> None:
            value = props.get(key)
            if value is None:
                return
            for item in [value] if isinstance(value, str) else value:
                line = Text(
                    item,
                    font=config.get(f"{role}.font"),
                    fontsize=config.get(f"{role}.fontsize"),
                    weight=config.get(f"{role}.fontweight"),
                    fill_color=config.get(f"{role}.color"),
                    max_width=max_width,
                )
                region.add(line)
                members.add(line)

        add_lines("subtitle", "cover.subtitle", max_width=region.width)
        if any(props.get(key) is not None for key in ("author", "date")):
            region.add(VSpace(1))
        add_lines("author", "cover.author")
        add_lines("date", "cover.author")

        self.current_slide.add(members)
        return members

    def cover_logos(self, logos: str | list[str], frame: Region) -> list[Image]:
        """Return the logos of a cover, set in a row inside ``frame``.

        ``logos`` is one image path or a list of them. Each becomes an
        :class:`Image` ``cover.logos.height`` cm tall; the row is spaced by
        ``cover.logos.gap`` and sits at the ``cover.logos.anchor`` point of
        ``frame``. The images are returned placed and attached to no slide
        and no region.
        """
        anchor = config.get("cover.logos.anchor")
        paths = [logos] if isinstance(logos, str) else logos
        row = [Image(path, height=config.get("cover.logos.height")) for path in paths]
        arrange(
            row,
            pos=frame.get_anchor_point(anchor),
            anchor=anchor,
            gap=config.get("cover.logos.gap"),
            direction="row",
        )
        return row

    def add_footer(self, show_total: bool = False) -> Group:
        """Build and return the current slide's footer: a page number in the
        ``footer`` role.

        The page number is the slide's ``number``, at the footer's right edge,
        set in ``footer.font``, ``footer.fontsize``, ``footer.fontweight`` and
        ``footer.color``. ``show_total`` appends ``/<total>`` from the
        presentation's ``total_slides``; asking for it without a declared total
        raises :class:`ValueError`. The group is returned, not added:
        :meth:`Presentation.end_slide` places it on the slide's first reveal
        step once the number is final.
        """
        footer_region = self.layout.get("footer")
        number = self.current_slide.number

        if show_total and self.total_slides is None:
            raise ValueError(
                "add_footer(show_total=True) needs a declared total in the presentation"
            )
        label = f"{number}/{self.total_slides}" if show_total else str(number)

        members = Group()
        num_el = Text(
            label,
            font=config.get("footer.font"),
            fontsize=config.get("footer.fontsize"),
            weight=config.get("footer.fontweight"),
            fill_color=config.get("footer.color"),
            pos=footer_region.get_anchor_point("center-right"),
            anchor="center-right",
        )
        members.add(num_el)

        return members

    def add_text(
        self,
        text: str,
        region: str = "active",
        *,
        floating: bool = False,
        align: HAlign | None = None,
        **text_kwargs,
    ) -> Text:
        """Create a wrapped :class:`Text` and add it to a region and the slide.

        ``region`` is the target region name. The text wraps at the region's
        width unless ``max_width`` is passed in ``text_kwargs``; the remaining
        keyword arguments are forwarded to :class:`Text`. With no ``text_align``,
        the wrapped lines follow ``align`` (see :meth:`Text.get_text_align`), so a
        single ``align`` both places the box and aligns its lines; pass
        ``text_align`` to override only the lines. The wrapped lines are
        spaced by ``line_gap``, the ``text.line_gap`` config value when not
        passed; the region's ``arrange_gap`` spaces the text from the elements
        stacked around it.

        With ``floating=True`` the text is not added to the region: the region's
        :meth:`~mate.composition.layout.Region.arrange` does not stack it and it
        keeps the ``pos``/``anchor`` passed in ``text_kwargs``. Setting either of
        those without it raises :class:`ValueError`.
        """
        check_placement_options("add text", floating, text_kwargs)
        target_region = self.resolve_region(region)
        indent = self.content_indent
        text_kwargs.setdefault("max_width", target_region.width - indent)
        el = Text(text, align=align, **text_kwargs)
        el.indent = indent
        self.current_slide.add(el)
        if not floating:
            target_region.add(el)
        return el

    def resolve_code_options(
        self,
        options: str,
        region: str,
        code_kwargs: dict,
        code_class: type[Code] = Code,
    ) -> tuple[Region, dict]:
        """Resolve a code fence's options into a target region and keyword arguments.

        ``options`` is the fence's verbatim property text (e.g.
        ``bg_color="gray", numbers=True``): each entry becomes a ``code_class``
        keyword argument, with ``region=<name>`` selecting the target region;
        entries win over ``code_kwargs``. An option that is not a ``code_class``
        parameter raises :class:`ValueError` naming it. The returned arguments
        span the region's width minus the ambient indent unless ``width`` is
        among them.
        """
        props = eval_props(options)
        region = props.pop("region", region)
        code_kwargs = {**code_kwargs, **props}
        valid_options = _fence_options(code_class, Code)
        unknown = sorted(set(code_kwargs) - valid_options)
        if unknown:
            names = ", ".join(repr(u) for u in unknown)
            valid = ", ".join(sorted(valid_options | {"region"}))
            raise ValueError(f"unknown code option(s) {names}; valid: {valid}")
        target_region = self.resolve_region(region)
        code_kwargs.setdefault("width", target_region.width - self.content_indent)
        return target_region, code_kwargs

    def add_code(
        self,
        source: str,
        language: str = "",
        options: str = "",
        region: str = "active",
        **code_kwargs,
    ) -> Code:
        """Create a :class:`~mate.elements.code.Code` block and add it to a
        region and the slide.

        ``options`` is a code fence's verbatim property text; see
        :meth:`resolve_code_options`. A template building another
        :class:`Code` subclass overrides this method and instantiates its own.
        """
        target_region, kwargs = self.resolve_code_options(options, region, code_kwargs)
        el = Code(source, language=language, **kwargs)
        el.indent = self.content_indent
        self.current_slide.add(el)
        target_region.add(el)
        return el

    def resolve_table_options(
        self,
        options: str,
        region: str,
        table_kwargs: dict,
        table_class: type[Table] = Table,
    ) -> tuple[Region, dict]:
        """Resolve a table fence's options into a target region and keyword arguments.

        ``options`` is the fence's verbatim property text (e.g.
        ``rules="grid", width="80%"``): each entry becomes a ``table_class``
        keyword argument, with ``region=<name>`` selecting the target region;
        entries win over ``table_kwargs``. An option that is not a
        ``table_class`` parameter raises :class:`ValueError` naming it.
        ``width`` is a length in cm or a ``"<n>%"`` string read as that
        percentage of the region's width, less the ambient indent, and comes
        back in cm. The returned arguments cap the table at that same
        available width unless ``max_width`` is among them.
        """
        props = eval_props(options)
        region = props.pop("region", region)
        table_kwargs = {**table_kwargs, **props}
        valid_options = _fence_options(table_class, Table)
        unknown = sorted(set(table_kwargs) - valid_options)
        if unknown:
            names = ", ".join(repr(u) for u in unknown)
            valid = ", ".join(sorted(valid_options | {"region"}))
            raise ValueError(f"unknown table option(s) {names}; valid: {valid}")
        target_region = self.resolve_region(region)
        available = target_region.width - self.content_indent
        table_kwargs["width"] = self.resolve_picture_extent(
            table_kwargs.get("width"), available
        )
        table_kwargs.setdefault("max_width", available)
        return target_region, table_kwargs

    def add_table(
        self,
        rows: list | str,
        options: str = "",
        region: str = "active",
        **table_kwargs,
    ) -> Table:
        """Create a :class:`~mate.elements.table.Table` and add it to a
        region and the slide.

        ``rows`` is a list of rows or the text of a Markdown pipe table (see
        :class:`~mate.elements.table.Table`). ``options`` is a table fence's
        verbatim property text; see :meth:`resolve_table_options`. A template
        building another :class:`Table` subclass overrides this method and
        instantiates its own.
        """
        target_region, kwargs = self.resolve_table_options(
            options, region, table_kwargs
        )
        el = Table(rows, **kwargs)
        el.indent = self.content_indent
        self.current_slide.add(el)
        target_region.add(el)
        return el

    def add_element(self, element: Element, region: str | None = None) -> Element:
        """Add a ready-made ``element`` to the current slide.

        The element floats: it keeps the ``pos`` and ``anchor`` it was built
        with and no region stacks it. Naming a ``region`` appends it to that
        region's stack, where
        :meth:`~mate.composition.layout.Region.arrange` sets its position.
        """
        element.indent = self.content_indent
        self.current_slide.add(element)
        if region is not None:
            self.resolve_region(region).add(element)
        return element

    def add_vspace(self, height: float, region: str = "active") -> VSpace:
        """Add a vertical spacer of ``height`` cm to a region's stack.

        ``region`` is the target region name. The spacer carries its own
        height into :meth:`Region.arrange`, opening that much vertical space
        between the elements stacked around it.
        """
        target_region = self.resolve_region(region)
        spacer = VSpace(height)
        target_region.add(spacer)
        return spacer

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
        """Create an :class:`Image` and add it to a region and the slide.

        ``region`` is the target region name. A ``crop`` keyword names the
        sub-rectangle of the file to draw, and every dimension below is then
        the piece's. ``width`` and ``height`` are each either a length in cm
        or a ``"<n>%"`` string read as that percentage of the region's
        width/height. Setting one alone lets the other follow the file's
        aspect ratio; setting neither scales the image as large as it fits
        inside the region, binding whichever extent the image's aspect ratio
        reaches first. ``align``
        defaults to the ``image.align`` config value; the remaining keyword
        arguments are forwarded to :class:`Image`.

        With ``floating=True`` the image is not added to the region: the region's
        :meth:`~mate.composition.layout.Region.arrange` does not stack it and it
        keeps the ``pos``/``anchor`` passed in ``image_kwargs``. Setting either of
        those without it raises :class:`ValueError`.
        """
        check_placement_options("add image", floating, image_kwargs)
        target_region = self.resolve_region(region)
        width_cm, height_cm = self.resolve_picture_extents(
            width,
            height,
            target_region,
            lambda: Image(path, crop=image_kwargs.get("crop")),
        )
        image_kwargs.setdefault("align", config.get("image.align"))
        el = Image(path, width=width_cm, height=height_cm, **image_kwargs)
        el.indent = self.content_indent
        self.current_slide.add(el)
        if not floating:
            target_region.add(el)
        return el

    def add_video(
        self,
        path: str,
        region: str = "active",
        *,
        floating: bool = False,
        width: float | str | None = None,
        height: float | str | None = None,
        **video_kwargs,
    ) -> Video:
        """Create a :class:`Video` and add it to a region and the slide.

        ``region`` is the target region name. The video takes its place and
        size from its preview image, the way :meth:`add_image` places an
        image: ``width`` and ``height`` are each either a length in cm or a
        ``"<n>%"`` string read as that percentage of the region's
        width/height. Setting one alone lets the other follow the preview's
        aspect ratio; setting neither scales the video as large as it fits
        inside the region, binding whichever extent the preview's aspect ratio
        reaches first. ``align`` defaults to the ``video.align`` config value;
        the remaining keyword arguments are forwarded to :class:`Video`.

        With ``floating=True`` the video is not added to the region: the
        region's :meth:`~mate.composition.layout.Region.arrange` does not stack
        it and it keeps the ``pos``/``anchor`` passed in ``video_kwargs``.
        Setting either of those without it raises :class:`ValueError`.
        """
        check_placement_options("add video", floating, video_kwargs)
        target_region = self.resolve_region(region)
        width_cm, height_cm = self.resolve_picture_extents(
            width,
            height,
            target_region,
            lambda: Video(path, preview=video_kwargs.get("preview")),
        )
        video_kwargs.setdefault("align", config.get("video.align"))
        el = Video(path, width=width_cm, height=height_cm, **video_kwargs)
        el.indent = self.content_indent
        self.current_slide.add(el)
        if not floating:
            target_region.add(el)
        return el

    def add_mate_figure(
        self,
        path: str,
        region: str = "active",
        *,
        floating: bool = False,
        pos: VecLike | None = None,
        anchor: Anchor | None = None,
        **group_kwargs,
    ) -> Group:
        """Execute a figure file and add its content to a region and the slide.

        ``path`` is a Python file, resolved against the working directory
        like an image path. It must hold exactly one module-level
        :class:`~mate.core.figure.Figure`. The file runs in this process
        with a non-main ``__name__`` and with its own directory on
        ``sys.path``, as under a direct ``python <file>`` run: a ``write()``
        guarded under ``if __name__ == "__main__":`` does not fire, sibling
        modules import normally, palette color names resolve against the
        deck palette, and every id (the ``id`` keyword
        here, which tags the group, or ids authored inside the file) enters
        the registry. The instance's elements are wrapped in a
        :class:`Group` added to the region and the slide; the remaining
        keyword arguments are forwarded to :class:`Group`.

        With ``floating=True`` the group is not added to the region: given
        ``pos`` it is moved there with its ``anchor`` point on it, otherwise
        it keeps the coordinates authored in the file. Setting ``pos`` or
        ``anchor`` without it raises :class:`ValueError`.
        """
        check_placement_options(
            "add mate figure", floating, {"pos": pos, "anchor": anchor}
        )
        target_region = self.resolve_region(region)
        if not Path(path).is_file():
            raise ValueError(f"add mate figure: no such file: {path!r}")
        directory = str(Path(path).resolve().parent)
        sys.path.insert(0, directory)
        try:
            namespace = runpy.run_path(path)
        finally:
            sys.path.remove(directory)
        figures = {id(v): v for v in namespace.values() if isinstance(v, Figure)}
        if len(figures) != 1:
            raise ValueError(
                f"add mate figure: {path!r} must hold exactly one module-level "
                f"Figure; found {len(figures)}"
            )
        (figure,) = figures.values()
        group = Group(
            children=figure.elements, anchor=anchor or "center", **group_kwargs
        )
        group.indent = self.content_indent
        self.current_slide.add(group)
        if floating:
            if pos is not None:
                group.move_to(pos)
        else:
            target_region.add(group)
        return group

    def mask_image(
        self,
        id: IDKey,
        x: float = 0.0,
        y: float = 0.0,
        width: float = 1.0,
        height: float = 1.0,
    ) -> None:
        """Mask every image registered under ``id`` down to a window of itself.

        ``(x, y, width, height)`` are fractions of the picture the image
        draws; see :meth:`~mate.elements.image.Image.mask`. The mask applies
        from the reveal step of this call onward, and the picture stays where
        it is.
        """
        self.modify(id, mask=(x, y, width, height))

    def unmask_image(self, id: IDKey) -> None:
        """Drop the mask from every image registered under ``id``.

        The whole picture shows again from the reveal step of this call onward.
        """
        self.modify(id, mask=None)

    def _edit_targets(self, target: IDKey | Element, command: str) -> list[Element]:
        """Return the elements ``target`` names: itself, or those registered
        under it as an id. Raises :class:`ValueError` naming ``command`` on an
        id no element carries."""
        if isinstance(target, Element):
            return [target]
        try:
            return id_registry.get(target)
        except KeyError:
            raise ValueError(f"{command}: no element with id {target!r}") from None

    @staticmethod
    def _check_props(targets: list[Element], props: dict, command: str) -> None:
        """Raise :class:`ValueError` on a property some target cannot apply."""
        for el in targets:
            for name in props:
                if not callable(el.resolve_prop(name)):
                    raise ValueError(
                        f"{command}: {type(el).__name__} has no "
                        f"'set_{name}' or '{name}' method"
                    )

    def modify(self, target: IDKey | Element, **props) -> None:
        """Apply ``props`` to ``target``: an element, or every element
        registered under an id.

        For each ``name=value`` pair, ``set_<name>(value)`` is called when the
        element defines it, otherwise ``<name>(value)``: ``color="red"`` calls
        ``set_color("red")`` and ``shift=(1, 0)`` calls ``shift((1, 0))``. A
        ``name`` matching neither raises :class:`ValueError`. The change applies
        from the reveal step of this call onward.
        """
        targets = self._edit_targets(target, "modify")
        self._check_props(targets, props, "modify")

        def update(el: Element, t: float) -> None:
            for name, value in props.items():
                el.apply_prop(name, value)

        step = len(self.current_slide.steps) - 1
        self._modifies.append(
            (targets, update, step, None, f"modify: {target!r}", self._block_line)
        )

    def animate(
        self,
        target: IDKey | Element,
        update: Update | None = None,
        *,
        duration: float | None = None,
        easing: str | Callable[[float], float] | None = None,
        delay: float = 0.0,
        **props,
    ) -> None:
        """Change ``target`` as :meth:`modify` does, and play the change.

        ``target`` is an element, or the id of every element to animate. The
        change is given one of two ways:

        - ``props``, the properties of a :meth:`modify`, each interpolated
          from the element's current state: ``shift=(3, 0)``, ``rotate=90``,
          ``scale=2``, ``move_to=(0, 1)``, ``opacity=0``, ``color="red"``, or
          any property with a number or a solid colour for a value. One that
          does not interpolate raises :class:`ValueError`.
        - ``update``, a function ``(element, t)`` that edits the element for
          progress ``t``, from ``0`` (the start) to ``1`` (the end). Each call
          receives the element as it was before the animation.

        The element holds the end state from the reveal step of this call
        onward. An output that plays animations (the HTML one) runs the
        change when the step's page is shown after the page before it; every
        other output draws the end state. The animations of one step share a
        clock that starts when the page shows.

        Parameters
        ----------
        target : IDKey or Element
            What to animate.
        update : callable, optional
            The function ``(element, t)``; given in place of ``props``.
        duration : float, optional
            Seconds the animation lasts. Defaults to ``animation.duration``.
        easing : str or callable, optional
            ``"linear"``, ``"ease-in"``, ``"ease-out"``, ``"ease-in-out"``, or
            a function mapping the fraction of the duration passed to ``t``.
            Defaults to ``animation.easing``.
        delay : float, optional
            Seconds after the page shows before the animation starts.
        **props
            The properties to interpolate; given in place of ``update``.
        """
        targets = self._edit_targets(target, "animate")
        if (update is None) == (not props):
            raise ValueError(
                "animate: give either properties to interpolate, as in "
                "shift=(2, 0), or one function (element, t)"
            )
        if update is None:
            self._check_props(targets, props, "animate")
            update = interpolate_props(props)
        elif not callable(update):
            raise ValueError(
                f"animate: the second argument is a function (element, t), got {update!r}"
            )
        if duration is None:
            duration = config.get("animation.duration")
        if duration <= 0 or delay < 0:
            raise ValueError(
                f"animate: duration is positive and delay is not negative, got "
                f"duration={duration!r}, delay={delay!r}"
            )
        timing = AnimationTiming(
            float(delay),
            float(duration),
            resolve_easing(config.get("animation.easing") if easing is None else easing),
        )
        step = len(self.current_slide.steps) - 1
        self._modifies.append(
            (targets, update, step, timing, f"animate: {target!r}", self._block_line)
        )

    def reveal(self, *ids: IDKey) -> None:
        """Show every element registered under each of ``ids``, from this reveal
        step onward: ``modify(id, hidden=False)`` per id."""
        for id in ids:
            self.modify(id, hidden=False)

    def hide(self, *ids: IDKey) -> None:
        """Hide every element registered under each of ``ids``, from this reveal
        step onward, its box held in place: ``modify(id, hidden=True)`` per id."""
        for id in ids:
            self.modify(id, hidden=True)

    def _resolve_modifies(self) -> None:
        """Apply the deferred ``modify`` and ``animate`` calls.

        Runs after regions are arranged. Edits are grouped by the root element
        containing each target. For each reveal step that carries an edit, the
        root is cloned with every edit up to and including that step applied,
        and from that step onward the clone stands in for the previous version,
        in its place in the draw order. A clone whose root a region stacks is held on the point its
        edit fixes (see :meth:`_hold_clone_edges`).

        A step that carries an animation also records the root's
        :class:`~mate.core.animation.AnimationSamples` on the slide: copies of
        the root at ``animation.fps`` evenly spaced times per second over the
        seconds the step's animations take together, each with the earlier
        steps' edits applied whole and the step's own edits at the progress
        their timing gives them (an edit with no timing applies whole).
        """
        slide = self.current_slide

        # root id -> (root, [(step, members, update, timing), ...]); ``members``
        # are the targets of one edit that descend from this root.
        buckets: dict[int, tuple[Element, list[tuple]]] = {}
        # step -> seconds its animations take together.
        durations: dict[int, float] = {}
        # root id -> the step an overwrite or an alternate replaces it at.
        replaced_at: dict[int, int] = {}
        for replaced_step, el in [*slide.replaced, *(entry[:2] for entry in slide.stand_ins)]:
            replaced_at[id(el)] = min(replaced_step, replaced_at.get(id(el), replaced_step))
        for targets, update, step, timing, call, line in self._modifies:
            if timing is not None:
                durations[step] = max(durations.get(step, 0.0), timing.end)
            members_by_root: dict[int, list[Element]] = {}
            for el in targets:
                root = el
                while root.parent is not None:
                    root = root.parent
                if replaced_at.get(id(root), step + 1) <= step:
                    error = ValueError(
                        f"{call} is replaced by an overwrite or an alternate "
                        f"at this step or an earlier one; edit what replaces it"
                    )
                    if line is not None:
                        error.deck_line = line
                    raise error
                members_by_root.setdefault(id(root), []).append(el)
                buckets.setdefault(id(root), (root, []))
            for root_id, members in members_by_root.items():
                buckets[root_id][1].append((step, members, update, timing))

        held: list[tuple[Element, Element, float]] = []
        # (root, final clone, samples, align fraction) per sampled root a
        # region stacks.
        held_samples: list[tuple[Element, Element, AnimationSamples, float]] = []
        for root, edits in buckets.values():
            steps = sorted({edit[0] for edit in edits})
            align_fraction = self._stack_align_fraction(root)
            previous = root
            for step in steps:
                earlier = [edit for edit in edits if edit[0] < step]
                current = [edit for edit in edits if edit[0] == step]
                if any(edit[3] is not None for edit in current):
                    samples = self._sample_animation(
                        root, earlier, current, step, durations[step]
                    )
                    slide.animations.append(samples)
                    clone = samples.final[id(samples.start)]
                    if align_fraction is not None:
                        held_samples.append((root, clone, samples, align_fraction))
                else:
                    mapping: dict[int, Element] = {}
                    clone = root._copy(mapping)
                    for _, members, update, _ in earlier + current:
                        for el in members:
                            update(mapping[id(el)], 1.0)
                slide.stand_ins.append((step, previous, clone))
                previous = clone
                if align_fraction is not None:
                    held.append((root, clone, align_fraction))
        self._hold_sample_edges(held, held_samples)
        self._modifies = []

    @classmethod
    def _hold_sample_edges(
        cls,
        held: list[tuple[Element, Element, float]],
        held_samples: list[tuple[Element, Element, AnimationSamples, float]],
    ) -> None:
        """Hold every clone in ``held`` and the samples of ``held_samples``.

        The first sample of each sampled root is held with the clones (see
        :meth:`_hold_clone_edges`). When it measures the size of the final
        clone, the root keeps one size over the animation and every other
        sample takes the final clone's translation; otherwise each sample is
        measured and held on its own.
        """
        before = {id(final): final._pos for _, final, _, _ in held_samples}
        cls._hold_clone_edges(
            held
            + [
                (root, samples.samples[0][0], fraction)
                for root, _, samples, fraction in held_samples
            ]
        )
        resized: list[tuple[Element, Element, float]] = []
        for root, final, samples, fraction in held_samples:
            rest = [sample for sample, _ in samples.samples[1:]]
            if final.get_bbox()[2:] == samples.samples[0][0].get_bbox()[2:]:
                delta = final._pos - before[id(final)]
                for sample in rest:
                    sample._translate(delta)
                    sample._apply_translation_to_bbox_cache(delta)
            else:
                resized.extend((root, sample, fraction) for sample in rest)
        cls._hold_clone_edges(resized)

    @staticmethod
    def _sample_animation(
        root: Element,
        earlier: list[tuple],
        current: list[tuple],
        step: int,
        duration: float,
    ) -> AnimationSamples:
        """Return the states ``root`` goes through while ``step`` animates.

        ``earlier`` are the edits of the steps before and ``current`` those
        of ``step``, each ``(step, members, update, timing)``. The state
        before the step is a copy of ``root`` with ``earlier`` applied; every
        sample and the final state are copies of it with ``current`` applied
        in call order. A target whose position takes a measurement to read
        (an inline node, a group, a node with children) is measured once in
        that state, and every copy starts from the boxes it filled.
        """
        start_mapping: dict[int, Element] = {}
        start = root._copy(start_mapping)
        for _, members, update, _ in earlier:
            for el in members:
                update(start_mapping[id(el)], 1.0)
        targets = [
            (start_mapping[id(el)], update, timing)
            for _, members, update, timing in current
            for el in members
        ]
        measured = [
            node
            for node, _, timing in targets
            if timing is not None
            and (node.placement != "fixed" or isinstance(node, Group) or node.children)
        ]
        if measured:
            measure_all(measured)

        def state(time: float | None) -> tuple[Element, dict[int, Element]]:
            mapping: dict[int, Element] = {}
            copy = start._copy(mapping)
            stack = [start]
            while stack:
                node = stack.pop()
                mapping[id(node)]._bbox = node._bbox
                stack.extend(node.children)
            for node, update, timing in targets:
                whole = timing is None or time is None
                update(mapping[id(node)], 1.0 if whole else timing.progress(time))
            return copy, mapping

        count = max(1, round(duration * config.get("animation.fps")))
        samples = AnimationSamples(
            step=step,
            duration=duration,
            start=start,
            final=state(None)[1],
            samples=[state(duration * index / count) for index in range(count + 1)],
        )
        return samples

    def _stack_align_fraction(self, el: Element) -> float | None:
        """Return the fraction of ``el``'s width that its region's stack pins.

        Mirrors the horizontal placement of
        :func:`~mate.composition.arrange.arrange`: the element's own ``align``,
        falling back to the horizontal half of the region's anchor. ``None``
        for an element no region stacks, whose ``pos`` and ``anchor`` place it
        on their own.
        """
        try:
            region = self._region_of(el)
        except ValueError:
            return None
        if el.align is not None:
            return ALIGN_FRACTION[el.align]
        return anchor_offsets(region.anchor)[0]

    @classmethod
    def _hold_clone_edges(cls, held: list[tuple[Element, Element, float]]) -> None:
        """Translate each clone back onto the point its edit holds fixed.

        The default hold is the pair of box edges the stack gave the root:
        ``arrange`` places a stacked element by its top edge and by the
        horizontal edge ``align_fraction`` names, and an edit that changes the
        element's size moves both. An edit carrying a fixed point of its own
        holds that one instead (see :meth:`_hold_mask_window`). A displacement
        the edit asks for shows up as a change of the stored position and is
        added back on top, so a ``shift`` still lands where it wanted. Every
        element is measured in one batch, and the translation carries into the
        bbox cache the measurement filled.
        """
        if not held:
            return
        measure_all([el for root, clone, _ in held for el in (root, clone)])
        for root, clone, align_fraction in held:
            hold = cls._hold_mask_window(root, clone)
            if hold is None:
                root_x, root_y, root_w, root_h = root.get_bbox()
                clone_x, clone_y, clone_w, clone_h = clone.get_bbox()
                root_edge = root_x + (align_fraction - 0.5) * root_w
                clone_edge = clone_x + (align_fraction - 0.5) * clone_w
                hold = Vec(
                    root_edge - clone_edge,
                    (root_y + root_h / 2) - (clone_y + clone_h / 2),
                )
            delta = hold + (clone._pos - root._pos)
            clone._translate(delta)
            clone._apply_translation_to_bbox_cache(delta)

    @staticmethod
    def _hold_mask_window(root: Element, clone: Element) -> Vec | None:
        """Return the translation that leaves ``clone``'s mask window in place.

        A mask covers a picture that stays where it is: the fixed point of the
        edit is the whole picture, and the window lands on the part of it that
        was already there. Dividing the root's bbox by its own window gives the
        picture's size, which locates its top-left corner; the clone's window
        sits at its own fractions of that. ``None`` when the edit leaves the
        mask of an image root alone, in which case the stack owns the hold.
        """
        if not isinstance(root, Image) or root.mask_window == clone.mask_window:
            return None
        rx, ry, rw, rh = root.mask_window or (0.0, 0.0, 1.0, 1.0)
        cx, cy, _, _ = clone.mask_window or (0.0, 0.0, 1.0, 1.0)
        root_x, root_y, root_w, root_h = root.get_bbox()
        clone_x, clone_y, clone_w, clone_h = clone.get_bbox()
        full_w, full_h = root_w / rw, root_h / rh
        image_left = (root_x - root_w / 2) - rx * full_w
        image_top = (root_y + root_h / 2) + ry * full_h
        return Vec(
            (image_left + cx * full_w) - (clone_x - clone_w / 2),
            (image_top - cy * full_h) - (clone_y + clone_h / 2),
        )

    def resolve_picture_extents(
        self,
        width: float | str | None,
        height: float | str | None,
        target_region: Region,
        natural_picture: Callable[[], Picture],
    ) -> tuple[float | None, float | None]:
        """Resolve the ``width`` and ``height`` a picture takes in
        ``target_region`` to cm.

        Each is a length in cm or a ``"<n>%"`` string read as that percentage
        of the region's width, less the ambient indent, or of its height. With
        neither set, the picture is as large as it fits inside the region,
        binding whichever extent its aspect ratio reaches first:
        ``natural_picture`` builds it at its natural size to read that ratio,
        and is called only then.
        """
        available_width = target_region.width - self.content_indent
        width_cm = self.resolve_picture_extent(width, available_width)
        height_cm = self.resolve_picture_extent(height, target_region.height)
        if width_cm is None and height_cm is None:
            natural = natural_picture()
            picture_aspect = natural.get_width() / natural.get_height()
            region_aspect = available_width / target_region.height
            if picture_aspect >= region_aspect:
                width_cm = available_width
            else:
                height_cm = target_region.height
        return width_cm, height_cm

    @staticmethod
    def resolve_picture_extent(
        value: float | str | None, region_extent: float
    ) -> float | None:
        """Resolve a picture dimension to cm.

        ``None`` stays ``None``; a number is taken as centimetres; a
        ``"<n>%"`` string is that percentage of ``region_extent``.
        """
        if value is None:
            return None
        if isinstance(value, str):
            return float(value.rstrip("%")) / 100.0 * region_extent
        return value

    # --- Aliases ------------------------------------------------------------
    add = add_element
    vspace = add_vspace
    grid = create_grid
    region = set_active_region
