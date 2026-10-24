from __future__ import annotations

from typing import Iterable

from ..core.element import Anchor, Element, HAlign, Placement
from ..core.registry import IDKey
from ..core.drawable import Drawable
from ..core.vec import Vec, VecLike


def _check_parentless(element: Element) -> None:
    """Raise if ``element`` already has a parent: an element belongs to one group."""
    if element.parent is not None:
        name = type(element).__name__
        raise ValueError(
            f"This {name} already has a parent ({type(element.parent).__name__}): "
            f"an element belongs to one group. Pass a new {name} or a copy()."
        )


class Group(Drawable):
    """Composite container with no markup of its own.

    A :class:`Group` is a real tree node: its children are reparented
    to it on construction (or via :meth:`add`), its bbox is the union
    of the children's bboxes, and it participates in measurement and
    rendering like any element with no intrinsic markup. Movement
    (``move_to`` / ``shift``) follows the base :class:`Element`
    behavior — every fixed descendant translates as a unit.

    :class:`Group` inherits :class:`~mate.core.drawable.Drawable` purely
    so its ``set_fill_color`` / ``set_stroke_color`` / ... methods can
    bulk-overwrite the style of its subtree. The Group itself has no
    rendered body, so its own ``fill_color`` / ``stroke_color`` /
    ``fill_opacity`` / ``stroke_width`` are inert at render time — only
    the descendants' values matter.

    Parameters
    ----------
    children : iterable of :class:`Element`, optional
        Initial members. Each one's ``parent`` is set to this group; one
        that already has a parent raises ``ValueError``. More can be
        appended later via :meth:`add`. Positional.
    anchor, align, placement, z_order, id, fill_color, stroke_color, fill_opacity, stroke_width, stroke_dash, stroke_cap, stroke_join, stroke_opacity
        Keyword-only. See :class:`~mate.core.drawable.Drawable`.

    A group has no position of its own: it sits where its children sit.
    :meth:`~mate.core.element.Element.move_to` places the whole unit with
    the group's ``anchor`` point on the target, and ``pos`` at construction
    raises.
    """

    def __init__(
        self,
        children: Iterable[Element] | None = None,
        *,
        pos: VecLike | None = None,
        anchor: Anchor = "center",
        align: HAlign | None = None,
        placement: Placement = "fixed",
        z_order: float | None = None,
        id: IDKey | list[IDKey] | None = None,
        fill_color: str | None = None,
        stroke_color: str | None = None,
        fill_opacity: float | None = None,
        stroke_width: float | None = None,
        stroke_dash: str | list[float] | None = None,
        stroke_cap: str | None = None,
        stroke_join: str | None = None,
        stroke_opacity: float | None = None,
    ) -> None:
        super().__init__(
            pos=pos,
            anchor=anchor,
            align=align,
            placement=placement,
            z_order=z_order,
            id=id,
            fill_color=fill_color,
            stroke_color=stroke_color,
            fill_opacity=fill_opacity,
            stroke_width=stroke_width,
            stroke_dash=stroke_dash,
            stroke_cap=stroke_cap,
            stroke_join=stroke_join,
            stroke_opacity=stroke_opacity,
        )
        if pos is not None:
            raise ValueError(
                "Group takes no 'pos': a group sits where its children sit. "
                "Build it and call move_to(pos) to place the whole unit."
            )
        if children:
            children = list(children)
            for element in children:
                _check_parentless(element)
            self._take_children(children)

    def _repr_fields(self) -> str:
        return f"children={len(self.children)}"

    def add(self, element: Element) -> Element:
        """Append ``element`` to the group, reparenting it.

        Invalidates the tree's bbox cache and returns ``element`` (not the
        group), so the freshly added child can be chained on. Raises
        ``ValueError`` if ``element`` already has a parent.
        """
        _check_parentless(element)
        element.parent = self
        self.children.append(element)
        self._invalidate_tree()
        return element

    def remove(self, element: Element) -> Element:
        """Detach ``element`` from the group, clearing its ``parent``.

        Invalidates the tree's bbox cache before unlinking, so the
        former subtree gets its own clean cache. Raises ``ValueError``
        if ``element`` is not a direct child of this group.

        Returns the removed element so the caller can re-attach it
        elsewhere.
        """
        if element.parent is not self:
            raise ValueError("element is not a child of this group")
        self._invalidate_tree()
        self.children.remove(element)
        element.parent = None
        return element

    def set_align(self, align: HAlign | None) -> Group:
        """Set this group's alignment and propagate it to every child.

        Aligning the group places the whole unit; propagating reaches text
        children so their wrapped lines follow the same alignment.
        """
        super().set_align(align)
        for child in self.children:
            child.set_align(align)
        return self

    def set_text_align(self, text_align: HAlign | None) -> Group:
        """Propagate a line alignment to every child that accepts one."""
        for child in self.children:
            setter = getattr(child, "set_text_align", None)
            if setter is not None:
                setter(text_align)
        return self

    @property
    def center(self) -> Vec:
        """Return the union bbox center.

        A Group has no rendered body of its own, so its visual center
        is always the centre of the union of its children's bboxes.
        Under the centre-storage bbox convention this is just
        ``(bbox[0], bbox[1])``. Measures on cache miss; warm-cache
        calls are O(1).
        """
        cx, cy, _, _ = self.get_bbox()
        return Vec(cx, cy)

    def _current_anchor_point(self) -> Vec:
        """Return the union-bbox anchor point.

        Always measures (no stored-``_pos`` fast path): a Group's
        ``_pos`` is updated by :meth:`move_to` / :meth:`shift` but does
        not stay in sync when descendants are moved independently, so
        the only reliable read is via the union bbox.
        """
        return self.get_anchor_point(self._anchor)
