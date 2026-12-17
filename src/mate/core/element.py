from __future__ import annotations

import copy as _copy
import math
from typing import Iterable, Literal

from ..config import config
from .registry import IDKey, id_registry
from .vec import Vec, VecLike


_mid_counter = [0]


def _next_mid() -> int:
    """Return the next process-global element id (monotonic)."""
    _mid_counter[0] += 1
    return _mid_counter[0]


Placement = Literal["fixed", "inline", "omitted"]

Anchor = Literal[
    "top-left",
    "top-center",
    "top-right",
    "center-left",
    "center",
    "center-right",
    "bottom-left",
    "bottom-center",
    "bottom-right",
]

# Horizontal alignment of an element within its region, resolved by
# ``arrange``. ``None`` inherits the region's horizontal half.
HAlign = Literal["left", "center", "right"]

# Side of a box, as read by ``next_to``.
Side = Literal["top", "bottom", "left", "right"]

# Per side: the unit direction an element is pushed along, and the
# ``(target anchor, own anchor)`` pair each ``align`` value brings into
# contact.
_SIDE_CONTACTS: dict[
    Side, tuple[tuple[float, float], dict[str, tuple[Anchor, Anchor]]]
] = {
    "top": (
        (0.0, 1.0),
        {
            "left": ("top-left", "bottom-left"),
            "center": ("top-center", "bottom-center"),
            "right": ("top-right", "bottom-right"),
        },
    ),
    "bottom": (
        (0.0, -1.0),
        {
            "left": ("bottom-left", "top-left"),
            "center": ("bottom-center", "top-center"),
            "right": ("bottom-right", "top-right"),
        },
    ),
    "left": (
        (-1.0, 0.0),
        {
            "top": ("top-left", "top-right"),
            "center": ("center-left", "center-right"),
            "bottom": ("bottom-left", "bottom-right"),
        },
    ),
    "right": (
        (1.0, 0.0),
        {
            "top": ("top-right", "top-left"),
            "center": ("center-right", "center-left"),
            "bottom": ("bottom-right", "bottom-left"),
        },
    ),
}

# (h_mul, v_mul) such that the bbox centre is offset from ``_pos`` by
# ``((0.5 - h_mul) * w, (0.5 - v_mul) * h)``. Equivalently the anchor
# point is at ``bbox.centre + ((h_mul - 0.5) * w, (v_mul - 0.5) * h)``.
# left=0, center=0.5, right=1; bottom=0, center=0.5, top=1. Slide
# coordinates are y-up, so ``top-*`` anchors carry the larger ``v_mul``.
_ANCHOR_OFFSETS: dict[Anchor, tuple[float, float]] = {
    "top-left": (0.0, 1.0),
    "top-center": (0.5, 1.0),
    "top-right": (1.0, 1.0),
    "center-left": (0.0, 0.5),
    "center": (0.5, 0.5),
    "center-right": (1.0, 0.5),
    "bottom-left": (0.0, 0.0),
    "bottom-center": (0.5, 0.0),
    "bottom-right": (1.0, 0.0),
}


def anchor_offsets(anchor: Anchor) -> tuple[float, float]:
    """Return ``(h_mul, v_mul)`` for ``anchor`` (see :data:`_ANCHOR_OFFSETS`).

    A name outside the nine anchors raises :class:`ValueError` listing them.
    """
    offsets = _ANCHOR_OFFSETS.get(anchor)
    if offsets is None:
        raise ValueError(
            f"{anchor!r} is not an anchor. Valid anchors: "
            f"{', '.join(_ANCHOR_OFFSETS)}."
        )
    return offsets


def bbox_anchor_point(bbox: tuple[float, float, float, float], anchor: Anchor) -> Vec:
    """Return the position of ``anchor`` on a centre-based ``(x, y, w, h)`` box."""
    cx, cy, w, h = bbox
    h_mul, v_mul = anchor_offsets(anchor)
    return Vec(cx + (h_mul - 0.5) * w, cy + (v_mul - 0.5) * h)


def measure_all(elements: Iterable[Element]) -> None:
    """Fill ``_bbox`` for the given elements in a single Typst measurement pass.

    Groups the elements by tree root, dedupes, and runs one
    :class:`~mate.backends.typst.TypstMeasurer` over the unique roots.
    After this call, ``get_bbox`` / ``get_width`` / ``get_height`` on
    any of the given elements are cache hits until the next geometric
    mutation.

    The pass measures inline cursor positions only when one of
    ``elements`` actually needs them (see
    :func:`~mate.backends.typst.needs_inline_x`); a request for fixed
    elements alone runs the cheaper size-only pass, leaving inline
    descendants to be measured on demand.

    Useful before any layout helper that would otherwise pay one Typst
    query per element with a distinct tree root.
    """
    elements = list(elements)
    seen: dict[int, Element] = {}
    for el in elements:
        root = el._tree_root()
        seen.setdefault(id(root), root)
    if not seen:
        return
    from ..backends.typst import TypstMeasurer, needs_inline_x

    TypstMeasurer(list(seen.values())).measure(with_inline_x=needs_inline_x(elements))


def _clear_bbox_subtree(el: Element) -> None:
    """Drop the bbox cache on ``el`` and every descendant."""
    el._bbox = None
    for c in el.children:
        _clear_bbox_subtree(c)


def union_bbox(
    elements: list[Element],
) -> tuple[float, float, float, float]:
    """Return the centre-based ``(x, y, w, h)`` union bbox of ``elements``."""
    boxes = [el.get_bbox() for el in elements]
    left = min(cx - w / 2 for cx, _, w, _ in boxes)
    right = max(cx + w / 2 for cx, _, w, _ in boxes)
    bottom = min(cy - h / 2 for _, cy, _, h in boxes)
    top = max(cy + h / 2 for _, cy, _, h in boxes)
    return ((left + right) / 2, (bottom + top) / 2, right - left, top - bottom)


class Element:
    """Base class of every visual node that can appear on a slide.

    Every element exposes a uniform ``(x, y, w, h)`` bounding box in
    cm, where ``(x, y)`` is the geometric **centre** of the element and
    ``w``, ``h`` are positive extents. The four edges are derived as
    ``left = x - w/2``, ``right = x + w/2``, ``bottom = y - h/2``,
    ``top = y + h/2``. Elements form a tree via ``children``;
    measurement is a function of the tree alone — orphan elements (no
    slide membership, no parent) can call :meth:`get_bbox` and the
    measurer runs over their own subtree.

    Coordinate system
    -----------------
    Slide coordinates are in centimetres with origin at the slide's
    visual centre, ``+x`` pointing right and ``+y`` pointing up
    (mathematical convention). A slide of size ``(W, H)`` spans
    ``x ∈ [-W/2, +W/2]`` and ``y ∈ [-H/2, +H/2]``. The renderer
    translates this to Typst's native page coordinates (origin
    top-left, ``+y`` down) at emission time.

    Anchor model
    ------------
    Every element stores a single position ``_pos: Vec`` in slide
    coordinates together with an :data:`Anchor` mode ``_anchor`` that
    names which point of the bbox sits at ``_pos``. Nine anchors are
    supported — all combinations of vertical (``top``/``center``/
    ``bottom``) and horizontal (``left``/``center``/``right``) — written
    as hyphenated strings (``"top-left"``, ``"center"``,
    ``"bottom-right"``, ...). The renderer emits a ``#place`` block
    that shifts the body so its ``_anchor`` point lands at ``_pos``.

    With ``anchor="top-left"`` the renderer needs no inline measurement
    (the body's top edge sits at ``_pos.y`` directly, so the placement
    constants are known from ``_pos`` alone). Every other anchor uses
    Typst's ``measure(...)`` at compile time to subtract a fraction of
    the body's height/width; Python still doesn't measure for
    rendering, but the measurer fills ``_bbox`` for geometric queries.

    Placement
    ---------
    The :attr:`placement` enum decides how ``_pos`` is used:

    - ``"fixed"``   — drawn with its ``_anchor`` point at ``_pos``.
    - ``"inline"``  — flows within its parent's content; ``_pos`` is
      ignored at render time and reading the visual anchor point
      requires measurement. Used by :class:`~mate.elements.text.Text`
      subs created by ``[...](id=K)`` markup.
    - ``"omitted"`` — neither rendered nor measured; the element stays
      in the tree but contributes nothing.

    Movement
    --------
    Two mutators propagate to every fixed descendant so the whole
    subtree translates as a unit:

    - :meth:`move_to(p)` writes ``_pos = p`` and flips ``placement`` to
      ``"fixed"``. The visual delta is
      ``p - <current visual anchor point>``.
    - :meth:`shift(d)` adds ``d`` to ``_pos`` (accumulates over
      repeated calls). An ``"inline"`` element stays in its line and
      adds ``d`` to :attr:`offset` alone, drawn displaced from its slot.

    Both call :meth:`_translate` on every child with the same delta so
    that fixed descendants move together. ``"inline"`` children are not
    touched (their ``_pos`` is meaningless), but the recursion descends
    through them so that fixed grand-descendants still follow.

    Parameters
    ----------
    pos : VecLike, optional
        Initial anchor point in cm. Defaults to ``Vec(0, 0)``.
    anchor : Anchor, optional
        Which bbox point sits at ``pos``. Defaults to ``"center"``.
    align : HAlign or None, optional
        Horizontal alignment within the region that arranges this
        element: ``"left"``, ``"center"``, or ``"right"``. ``None``
        (default) inherits the region's horizontal half. Read by
        :func:`~mate.composition.arrange.arrange`; has no effect on a
        free element until it is arranged.
    placement : Placement, optional
        Initial placement state. Defaults to ``"fixed"``.
    z_order : float or None, optional
        Draw order among the elements placed on a slide: a higher value
        covers a lower one, and equal values keep the order in which the
        elements were added. ``None`` (default) takes the value of the
        nearest ancestor that carries one, and ``0`` when none does.
    id : IDKey or list[IDKey] or None, optional
        User-facing id(s). Accepts a single ``int``/``float``/``str`` or
        a list of them; stored normalized to a list. Each entry registers
        this element in :data:`~mate.core.registry.id_registry`.

    Attributes
    ----------
    pos : Vec
        Stored anchor point (read via the :attr:`pos` property).
    anchor : Anchor
        Stored anchor mode.
    align : HAlign or None
        See ``align`` parameter.
    center : Vec
        Visual center in slide coordinates. Property — measures on
        cache miss when the stored anchor is not already the center.
    placement : Placement
        See ``placement`` parameter.
    parent : Element or None
        Set automatically when this element is attached to another
        element's ``children``. Root elements (direct children of a
        :class:`~mate.core.presentation.Slide`) keep ``parent = None``.
    hidden : bool
        If ``True`` the element takes space but is not drawn.
    opacity : float or None
        Opacity of everything the element draws, in ``[0, 1]``; ``None``
        draws at ``1``. It multiplies ``fill_opacity`` and ``stroke_opacity``.
    z_order : float or None
        Own draw order, or ``None`` when it is inherited. See the ``z_order``
        parameter; :meth:`get_effective_z_order` resolves the chain.
    children : list[Element]
        Sub-elements forming the tree.
    id : list[IDKey]
        User-facing ids; empty when none. Clones from :meth:`copy` are
        born with an empty ``id`` and are not in the registry.
    _pos : Vec
        Storage backing :attr:`pos`. Internal hot paths read/write
        this directly.
    _anchor : Anchor
        Storage backing :attr:`anchor`.
    _mid : int
        Globally unique monotonic id (used by the backend for metadata).
    _bbox : tuple[float, float, float, float] or None
        Cached ``(x, y, w, h)`` in cm; ``None`` means not yet measured.
    """

    _pinned_fields: frozenset[str] = frozenset()
    """Fields a bulk set cascading from an ancestor leaves alone.

    A subclass whose look depends on holding its own value for a field lists
    it here: :meth:`_set_field` walks past that field on this node and carries
    on into its children. Setting the field on the node itself writes.
    """

    _intrinsic_size: bool = False
    """Whether :meth:`get_width` and :meth:`get_height` come from the
    element's own geometry, matching its measured size without a Typst query.
    """

    def __init__(
        self,
        *,
        pos: VecLike | None = None,
        anchor: Anchor = "center",
        align: HAlign | None = None,
        placement: Placement = "fixed",
        z_order: float | None = None,
        id: IDKey | list[IDKey] | None = None,
    ) -> None:
        self._pos: Vec = Vec(pos) if pos is not None else Vec(0, 0)
        anchor_offsets(anchor)
        self._anchor: Anchor = anchor
        # Rotation of this element's own body about its centre, in degrees
        # counterclockwise. Written by `rotate`; the backend emits the
        # matching `#rotate` and the measured bbox grows to the rotated
        # extents. Inert on nodes with no body of their own (a `Group`).
        self.angle: float = 0.0
        # Uniform scale of this element's own body about its centre. Written
        # by `scale` / `set_scale`; the backend emits the matching `#scale`
        # and the measured bbox reports the scaled size. A `Group` has no
        # body of its own: its value records the accumulated rigid factor
        # read by `set_scale`.
        self.scale_factor: float = 1.0
        self.align: HAlign | None = align
        self.indent: float = 0.0
        # Layout-relative displacement accumulated by `shift`. `arrange` adds it
        # on top of the stack position; an element placed directly carries it
        # unused.
        self.offset: Vec = Vec(0, 0)
        # True from a region's `add` to the `arrange` that places the element:
        # a `move_to` in between raises, the stack position replacing it.
        self._awaiting_arrange: bool = False
        self.placement: Placement = placement
        self.parent: Element | None = None
        self.hidden: bool = False
        # Opacity of everything the element draws, in [0, 1]; `None` draws
        # at 1. It multiplies the fill and stroke opacities.
        self.opacity: float | None = None
        # Draw order among placed elements; the renderer emits a higher `z_order`
        # later, over a lower one. Ties keep the order the elements were
        # added in. `None` takes the nearest ancestor's value.
        self.z_order: float | None = None if z_order is None else float(z_order)
        self.children: list[Element] = []
        self.id: list[IDKey] = []
        self._mid: int = _next_mid()
        self._bbox: tuple[float, float, float, float] | None = None
        if id is not None:
            keys = id if isinstance(id, list) else [id]
            for k in keys:
                self.id.append(k)
                id_registry.register(self, k)

    def _repr_fields(self) -> str:
        """Concrete intrinsic fields for ``repr``; the base contributes none."""
        return ""

    def __repr__(self) -> str:
        parts = [f"#{self._mid}"]
        if self.id:
            parts.append(f"id={self.id!r}")
        fields = self._repr_fields()
        if fields:
            parts.append(fields)
        return f"{type(self).__name__}({', '.join(parts)})"

    @property
    def pos(self) -> Vec:
        """Return the stored anchor point. Never measures."""
        return self._pos

    @pos.setter
    def pos(self, value: VecLike) -> None:
        self._pos = Vec(value)

    @property
    def anchor(self) -> Anchor:
        return self._anchor

    @property
    def center(self) -> Vec:
        """Return the current visual center in slide coordinates.

        Fast path when ``placement != "inline"`` *and* ``_anchor ==
        "center"``: returns ``_pos`` directly. Otherwise measures the
        bbox (one Typst query on cache miss) and returns its
        centre — which under the centre-storage bbox convention is
        ``(bbox[0], bbox[1])``.
        """
        if self.placement != "inline" and self._anchor == "center":
            return self._pos
        cx, cy, _, _ = self.get_bbox()
        return Vec(cx, cy)

    def get_anchor_point(self, anchor: Anchor) -> Vec:
        """Return the position of ``anchor`` on this element's bbox.

        Measures the bbox on cache miss (one Typst query), then offsets
        from its centre by the anchor's multipliers.
        """
        return bbox_anchor_point(self.get_bbox(), anchor)

    def _current_anchor_point(self) -> Vec:
        """Return the current visual position of this element's anchor.

        For ``"fixed"`` placement this is ``_pos`` directly (no
        measurement). For ``"inline"`` placement the anchor point is
        recovered from the measured bbox plus the anchor's offset
        multipliers. :class:`~mate.elements.group.Group` overrides this
        to always measure, since a Group's stored ``_pos`` is not
        guaranteed to track the union-bbox anchor point when descendants
        are moved independently.
        """
        if self.placement == "inline":
            return self.get_anchor_point(self._anchor)
        return self._pos

    def move_to(self, p: VecLike) -> Element:
        """Anchor the element at slide coordinates ``p`` and translate descendants.

        Sets ``_pos = p`` and forces ``placement = "fixed"``.
        Computes the visual delta against the current anchor point
        (which measures for inline/Group) and applies it to every fixed
        descendant, so the subtree translates as a unit.

        An element stacked in a region and not yet placed by it (a region
        places what it stacks when the slide closes) raises
        :class:`ValueError`: the stack position would replace ``p``.

        Geometric mutator: invalidates the bbox cache of this element's tree.
        """
        if self._awaiting_arrange:
            raise ValueError(
                f"{type(self).__name__}.move_to on an element stacked in a "
                "region: the region places it when the slide closes. shift(d) "
                "moves it from its place in the stack, floating=True gives it "
                "a position of its own, and a template moves it once placed, "
                "in on_slide_arranged."
            )
        new_pos = Vec(p)
        was_inline = self.placement == "inline"
        old_anchor = self._current_anchor_point()
        self._pos = new_pos
        self.placement = "fixed"
        delta = new_pos - old_anchor
        self._translate_children(delta)
        if was_inline:
            self._invalidate_tree()
        else:
            self._apply_translation_to_bbox_cache(delta)
        return self

    def shift(self, d: VecLike) -> Element:
        """Add ``d`` to ``_pos`` and translate descendants by the same delta.

        Accumulates over repeated calls (``shift((1, 0)).shift((1, 0))``
        ends up at ``+2cm`` on x). The same delta accumulates into
        :attr:`offset`, which :func:`~mate.composition.arrange.arrange` adds on
        top of the stack position; a shift carries through the ``arrange`` of a
        region element. An ``"inline"`` element (a span in its text, a
        fragment inside a math run) instead accumulates the delta into
        :attr:`offset` alone and stays in its line, where the backend renders
        it as an in-place ``#move``: its slot keeps its width, and the
        surrounding text does not reflow.

        Geometric mutator: invalidates the bbox cache of this element's tree.
        """
        delta = Vec(d)
        if self.placement == "inline" or self._is_math_fragment():
            self.offset = self.offset + delta
            self._invalidate_tree()
            return self
        self._pos = self._pos + delta
        self.offset = self.offset + delta
        self._translate_children(delta)
        self._apply_translation_to_bbox_cache(delta)
        return self

    def next_to(
        self,
        target: Element | VecLike,
        side: Side = "top",
        *,
        align: str = "center",
        gap: float | None = None,
    ) -> Element:
        """Place this element against one side of ``target``.

        ``target`` is another element or a point, a point being a box of zero
        size. ``side`` picks the side of the target box the element sits on and
        ``align`` where it sits along that side: ``"left"``, ``"center"`` or
        ``"right"`` on ``"top"`` and ``"bottom"``; ``"top"``, ``"center"`` or
        ``"bottom"`` on ``"left"`` and ``"right"``. ``gap`` is the distance in
        cm left between the two boxes, reading ``arrange.gap`` from the config
        when omitted.

        The two bounding boxes are what meet: the element lands in the same
        place whatever its own ``anchor`` is, and the anchor is left as it was.
        Both boxes are measured in one pass on a cache miss.

        Placement is absolute, like :meth:`move_to`: :attr:`offset` is left
        alone and a region's ``arrange`` does not re-add the displacement.
        """
        contacts = _SIDE_CONTACTS.get(side)
        if contacts is None:
            names = ", ".join(map(repr, _SIDE_CONTACTS))
            raise ValueError(f"{side!r} is not a side. Use one of {names}.")
        direction, anchors_by_align = contacts
        pair = anchors_by_align.get(align)
        if pair is None:
            names = ", ".join(map(repr, anchors_by_align))
            raise ValueError(
                f"{align!r} does not align an element on the {side!r} side of "
                f"another. Use one of {names}."
            )
        target_anchor, own_anchor = pair
        if gap is None:
            gap = config.get("arrange.gap")
        if isinstance(target, Element):
            if self._bbox is None or target._bbox is None:
                measure_all([self, target])
            point = target.get_anchor_point(target_anchor)
        else:
            point = Vec(target)
        contact = point + Vec(direction) * gap
        delta = contact - self.get_anchor_point(own_anchor)
        return self.move_to(self._current_anchor_point() + delta)

    def set_anchor(self, anchor: Anchor) -> Element:
        """Change the anchor mode in place.

        The stored ``_pos`` is not modified, so the visual position
        shifts to put the new anchor point at the same coordinate.
        Geometric mutator: invalidates the bbox cache of this element's
        tree (the bbox corners move).
        """
        anchor_offsets(anchor)
        self._anchor = anchor
        self._invalidate_subtree_and_ancestors()
        return self

    def rotate(self, angle: float, pivot: VecLike | None = None) -> Element:
        """Rotate this element and its fixed subtree rigidly by ``angle``.

        ``angle`` is in degrees, positive counterclockwise (slide
        coordinates are y-up). ``pivot`` is the centre of rotation in
        slide coordinates and defaults to this element's own visual
        centre. Every rendered piece of the fixed subtree re-orients by
        ``angle`` about its own centre and revolves about ``pivot``,
        giving a :class:`~mate.elements.group.Group` a single rigid turn.
        A piece already sitting at ``pivot`` spins in place: its
        position, anchor, and placement are untouched, and an inline run
        keeps flowing in its line. A piece the revolution displaces
        becomes ``"fixed"`` and is re-anchored to ``"center"`` at its
        revolved point. :class:`Group` nodes carry no body of their own
        and are left for their descendants to move.

        Geometric mutator: invalidates the bbox cache of this element's tree.
        """
        from ..elements.group import Group

        # A fragment inside a math run has no independent bbox and cannot be
        # placed on its own; it only spins within the equation.
        if self._is_math_fragment():
            self.angle += angle
            self._invalidate_tree()
            return self

        roots = self._place_roots()
        # A fixed piece anchored at its centre is centred on its position;
        # the others are measured, in one pass.
        measure_all(el for el in roots if el.placement == "inline" or el._anchor != "center")
        pivot_vec = self.center if pivot is None else Vec(pivot)
        theta = math.radians(angle)
        cos_t, sin_t = math.cos(theta), math.sin(theta)
        for el in roots:
            if isinstance(el, Group):
                continue
            el.angle += angle
            rel = el.center - pivot_vec
            if rel.x == 0 and rel.y == 0:
                # Spins about its own centre: no displacement. Placement
                # and anchor are left as they are, and an inline run
                # stays in flow.
                continue
            if el.placement == "inline":
                el.placement = "fixed"
            el._anchor = "center"
            el._pos = pivot_vec + Vec(
                cos_t * rel.x - sin_t * rel.y,
                sin_t * rel.x + cos_t * rel.y,
            )
        self._invalidate_tree()
        return self

    def scale(self, factor: float, origin: VecLike | None = None) -> Element:
        """Scale this element and its fixed subtree rigidly by ``factor``.

        ``factor`` multiplies the accumulated :attr:`scale_factor`
        (repeated calls compound). ``origin`` is the fixed point of the
        scaling in slide coordinates and defaults to this element's own
        visual centre. Every rendered piece of the fixed subtree scales
        its body by ``factor`` about its own centre and maps its centre to
        ``origin + factor * (centre - origin)``, giving a
        :class:`~mate.elements.group.Group` a single rigid enlargement.
        A piece whose centre sits at ``origin`` scales in place: its
        position, anchor, and placement are untouched, and an inline run
        keeps flowing in its line. A piece the mapping displaces becomes
        ``"fixed"`` and is re-anchored to ``"center"`` at its mapped
        point. :class:`Group` nodes carry no body of their own; their
        ``scale_factor`` records the accumulated rigid factor for
        :meth:`set_scale`.

        Geometric mutator: invalidates the bbox cache of this element's tree.
        """
        from ..elements.group import Group

        if factor <= 0:
            raise ValueError(f"scale factor must be positive, got {factor}")

        # A fragment inside a math run has no independent bbox and cannot be
        # placed on its own; it only scales within the equation.
        if self._is_math_fragment():
            self.scale_factor *= factor
            self._invalidate_tree()
            return self

        roots = self._place_roots()
        # A fixed piece anchored at its centre is centred on its position;
        # the others are measured, in one pass.
        measure_all(el for el in roots if el.placement == "inline" or el._anchor != "center")
        origin_vec = self.center if origin is None else Vec(origin)
        for el in roots:
            el.scale_factor *= factor
            if isinstance(el, Group):
                continue
            rel = el.center - origin_vec
            if rel.x == 0 and rel.y == 0:
                # Scales about its own centre: no displacement. Placement
                # and anchor are left as they are, and an inline run
                # stays in flow.
                continue
            if el.placement == "inline":
                el.placement = "fixed"
            el._anchor = "center"
            el._pos = origin_vec + factor * rel
        self._invalidate_tree()
        return self

    def set_scale(self, factor: float, origin: VecLike | None = None) -> Element:
        """Scale rigidly so the accumulated factor becomes ``factor``.

        Absolute counterpart of :meth:`scale`: applies
        ``factor / scale_factor`` about ``origin``, leaving the element at
        ``factor`` times its original size regardless of earlier scaling.
        """
        if factor <= 0:
            raise ValueError(f"scale factor must be positive, got {factor}")
        return self.scale(factor / self.scale_factor, origin)

    def _place_roots(self) -> list[Element]:
        """Return this element plus every fixed descendant (omitted pruned).

        These are exactly the nodes the backend gives their own ``#place``
        block; a rigid rotation transforms each of them independently.
        """
        roots: list[Element] = []

        def walk(el: Element, is_root: bool) -> None:
            if el.placement == "omitted":
                return
            if is_root or el.placement == "fixed":
                roots.append(el)
            for c in el.children:
                walk(c, False)

        walk(self, True)
        return roots

    def _is_math_fragment(self) -> bool:
        """Return whether this element is a fragment inside a math run.

        A math fragment renders inside one equation and has no independent
        bbox: it carries only local visual transforms (``rotate``, ``shift``),
        never its own placement.
        """
        node = self.parent
        while node is not None:
            if getattr(node, "is_math_run", False):
                return True
            node = node.parent
        return False

    def set_align(self, align: HAlign | None) -> Element:
        """Set the horizontal alignment within the arranging region.

        Takes effect at the next :meth:`Region.arrange`; it does not
        move an already-placed element, so the bbox cache is untouched.
        """
        self.align = align
        return self

    def _translate_children(self, delta: Vec) -> None:
        """Apply ``delta`` to every fixed descendant in this subtree.

        ``"inline"`` descendants are skipped for the position update
        (their ``_pos`` is irrelevant) but recursion descends
        through them so fixed grand-descendants still follow.
        ``"omitted"`` subtrees are pruned entirely.
        """
        if delta.x == 0 and delta.y == 0:
            return
        for c in self.children:
            c._translate(delta)

    def _translate(self, delta: Vec) -> None:
        if self.placement == "omitted":
            return
        if self.placement == "fixed":
            self._pos = self._pos + delta
        for c in self.children:
            c._translate(delta)

    def get_hidden(self) -> bool:
        """Return this element's own ``hidden`` flag (no ancestor walk)."""
        return self.hidden

    def get_placement(self) -> Placement:
        return self.placement

    def get_anchor(self) -> Anchor:
        return self._anchor

    def get_align(self) -> HAlign | None:
        """Return the horizontal alignment within the arranging region."""
        return self.align

    def get_pos(self) -> Vec:
        """Return the stored anchor point. Never measures."""
        return self._pos

    def get_parent(self) -> Element | None:
        """Return the owning :class:`Element`, or ``None`` for tree roots."""
        return self.parent

    def get_children(self) -> list[Element]:
        """Return ``children`` list; mutate via ``add``/``take_children``."""
        return self.children

    def get_id(self) -> list[IDKey]:
        """Return the user-facing ids assigned at construction (empty when none)."""
        return self.id

    def set_id(self, id: IDKey | list[IDKey]) -> Element:
        """Register one or more ids for this element in the id registry."""
        for key in id if isinstance(id, list) else [id]:
            self.id.append(key)
            id_registry.register(self, key)
        return self

    def get_effective_hidden(self) -> bool:
        """Return ``True`` if this element or any ancestor has ``hidden=True``."""
        el: Element | None = self
        while el is not None:
            if el.hidden:
                return True
            el = el.parent
        return False

    def set_hidden(self, hidden: bool, propagate: bool = True) -> Element:
        """Set ``hidden``; ``propagate`` (default) rewrites every descendant.

        Visual-only — does not invalidate the bbox cache. Walks every
        descendant regardless of type, since ``hidden`` is an
        :class:`Element` field (not gated by :class:`Drawable`).
        """
        self._set_field("hidden", hidden, propagate)
        return self

    def get_opacity(self) -> float | None:
        """Return ``opacity``; ``None`` draws at ``1``."""
        return self.opacity

    def set_opacity(self, opacity: float | None, propagate: bool = True) -> Element:
        """Set ``opacity``; ``propagate`` (default) rewrites every descendant.

        The opacity applies to everything the element draws, fill and stroke
        alike, on top of ``fill_opacity`` and ``stroke_opacity``. A picture
        is drawn at ``0`` or ``1`` outside the frames of an animation.
        Visual-only: does not invalidate the bbox cache.
        """
        self._set_field("opacity", opacity, propagate)
        return self

    def get_z_order(self) -> float | None:
        """Return this element's own draw order, ``None`` when inherited."""
        return self.z_order

    def get_effective_z_order(self) -> float:
        """Return the draw order in force: own ``z_order``, else the nearest ancestor's.

        ``0`` when neither this element nor any ancestor carries one.
        """
        el: Element | None = self
        while el is not None:
            if el.z_order is not None:
                return el.z_order
            el = el.parent
        return 0.0

    def set_z_order(self, z_order: float | None) -> Element:
        """Set this element's own draw order; ``None`` restores inheritance.

        Visual-only: does not invalidate the bbox cache. Every descendant
        without a value of its own follows.
        """
        self.z_order = None if z_order is None else float(z_order)
        return self

    def resolve_prop(self, name: str):
        """Return ``set_<name>`` if defined, else ``<name>``, else ``None``.

        Resolves a property name to the method that applies it: ``color``
        resolves to ``set_color``, ``shift`` to ``shift`` (which has no
        ``set_shift``).
        """
        return getattr(self, f"set_{name}", None) or getattr(self, name, None)

    def apply_prop(self, name: str, value: object) -> None:
        """Resolve ``name`` via :meth:`resolve_prop` and call it with ``value``.

        Raises :class:`ValueError` naming ``name`` when the element has neither
        a ``set_<name>`` nor a ``<name>`` method.
        """
        method = self.resolve_prop(name)
        if not callable(method):
            raise ValueError(
                f"{type(self).__name__} has no 'set_{name}' or '{name}' method "
                f"to apply property {name!r}"
            )
        method(value)

    def _set_field(self, field: str, value: object, propagate: bool) -> None:
        """Write ``field`` on ``self`` and optionally on every descendant that owns it.

        With ``propagate=True``, walks the subtree and sets the field on
        every node where ``hasattr(node, field)`` is true — so a
        :class:`Drawable`-only field (``fill_color`` etc.) skips plain
        :class:`Element` descendants automatically, and a class-specific
        intrinsic (``width``, ``radius``) only touches nodes that have it.
        A descendant listing the field in :attr:`_pinned_fields` keeps its own
        value and the walk carries on into its children. With
        ``propagate=False`` only the receiver is written.
        """
        if not propagate:
            setattr(self, field, value)
            return

        def walk(el: Element) -> None:
            if hasattr(el, field) and (el is self or field not in el._pinned_fields):
                setattr(el, field, value)
            for c in el.children:
                walk(c)

        walk(self)

    def get_bbox(self) -> tuple[float, float, float, float]:
        """Return the cached ``(x, y, w, h)``, measuring on cache miss.

        On cache miss, batches the measurement via :func:`measure_all`,
        which walks to the tree root and runs the backend measurer
        over that subtree. Membership in a :class:`Slide` is
        irrelevant — measurement is a function of the tree alone.
        """
        if self._bbox is None:
            measure_all([self])
        return self._bbox  # type: ignore[return-value]

    def _tree_root(self) -> Element:
        """Return the topmost ancestor reachable through ``parent``."""
        el = self
        while el.parent is not None:
            el = el.parent
        return el

    def get_width(self) -> float:
        """Return the bbox width in cm (measures on cache miss)."""
        return self.get_bbox()[2]

    def get_height(self) -> float:
        """Return the bbox height in cm (measures on cache miss)."""
        return self.get_bbox()[3]

    def _transformed_extents(self, width: float, height: float) -> tuple[float, float]:
        """Return the bbox extents of a ``width`` x ``height`` body box under
        this element's own transforms (scale, then rotation).

        The rotation extents are those of the rotated box, matching the
        backend's ``reflow: true``: ``w' = w|cos| + h|sin|`` and
        ``h' = w|sin| + h|cos|``. An intrinsic size read through this
        agrees with the measured bbox without a Typst query.
        """
        w = width * self.scale_factor
        h = height * self.scale_factor
        if not self.angle:
            return w, h
        theta = math.radians(self.angle)
        cos_t, sin_t = abs(math.cos(theta)), abs(math.sin(theta))
        return w * cos_t + h * sin_t, w * sin_t + h * cos_t

    def get_bbox_center(self) -> Vec:
        """Return the bbox center as a :class:`Vec`.

        Always measures (on cache miss), regardless of placement. Use
        :attr:`center` for the cheaper "anchor or measured" reading.
        """
        cx, cy, _, _ = self.get_bbox()
        return Vec(cx, cy)

    def copy(self) -> Element:
        """Public deep-copy entry point.

        Drives the two-pass copy protocol: subclasses override
        :meth:`_copy` (not this method) and use the shared ``mapping``
        to fix up cross-references between cloned descendants.
        """
        return self._copy({})

    def _copy(self, mapping: dict[int, Element]) -> Element:
        """Clone this node and recurse into ``children``.

        Uses :func:`copy.copy` to duplicate the instance's ``__dict__``,
        so subclasses with intrinsic-data fields (``w``, ``h``, ``r``,
        ``content``, ...) need no override at all. Identity-bearing
        fields (``_mid``, ``id``, ``parent``) are then reset, the bbox
        cache is dropped, and ``children`` is deep-cloned via the
        recursion. Only subclasses with **cross-references between
        descendants** (e.g. :class:`Text` and its ``subs``) override
        this method to remap those references via ``mapping``.

        Parameters
        ----------
        mapping : dict[int, Element]
            ``id(old) -> new`` accumulator shared across the whole copy.
        """
        new = _copy.copy(self)
        new._mid = _next_mid()
        new._bbox = None
        new._awaiting_arrange = False
        new.id = []
        new.parent = None
        new.take_children([c._copy(mapping) for c in self.children])
        mapping[id(self)] = new
        return new

    def take_children(self, children: list[Element]) -> None:
        """Make ``children`` the children of this element.

        The list replaces the element's children whole, and each child takes
        this element as its ``parent``. It fills an element under
        construction with nodes built apart from it: a ``Text`` made from no
        source (``Text(None, ...)``) takes the leaf texts of its line. The
        bbox cache is left as it is; :meth:`~mate.elements.group.Group.add`
        appends to a group already measured.
        """
        self.children = children
        for c in children:
            c.parent = self

    def _apply_translation_to_bbox_cache(self, delta: Vec) -> None:
        """Shift the cached bbox of this subtree by ``delta`` in place.

        A pure translation (this element stays ``"fixed"`` while its
        anchor point moves by ``delta``) moves every descendant's bbox
        by exactly ``delta`` and leaves all extents unchanged, so the
        cache can be updated instead of dropped and re-measured. The
        bbox of every strict ancestor is a function of this subtree
        (a :class:`~mate.elements.group.Group` union, or inline-flow
        geometry threaded from a fixed ancestor) and is dropped so the
        next :meth:`get_bbox` recomputes it.
        """
        if delta.x == 0 and delta.y == 0:
            return

        def translate(el: Element) -> None:
            if el._bbox is not None:
                x, y, w, h = el._bbox
                el._bbox = (x + delta.x, y + delta.y, w, h)
            for c in el.children:
                translate(c)

        translate(self)
        self._invalidate_ancestors()

    def _invalidate_subtree_and_ancestors(self) -> None:
        """Drop the bbox cache on this subtree and every strict ancestor.

        For a geometric change that is not a pure translation (an anchor
        flip moves the bbox corners by a content-dependent amount), the
        subtree must be re-measured. Ancestors depend on the subtree and
        are dropped too.
        """
        _clear_bbox_subtree(self)
        self._invalidate_ancestors()

    def _invalidate_ancestors(self) -> None:
        """Drop the bbox cache on every strict ancestor up to the root."""
        p = self.parent
        while p is not None:
            p._bbox = None
            p = p.parent

    def _invalidate_tree(self) -> None:
        """Drop the bbox cache for every node in this element's tree.

        Walks to the tree root and clears ``_bbox`` on every descendant.
        Used when an element leaves its parent's inline flow (an
        ``"inline"`` to ``"fixed"`` transition): the flowed position of
        the remaining inline siblings shifts, so the whole tree's cache
        must be re-measured on the next :meth:`get_bbox` call.
        """
        _clear_bbox_subtree(self._tree_root())
