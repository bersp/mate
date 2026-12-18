from __future__ import annotations

from ..core.element import Anchor, Element, HAlign, Placement
from ..core.registry import IDKey
from ..core.vec import VecLike


class Picture(Element):
    """Element drawn as a picture from a file, sized by the backend.

    ``width`` and ``height`` are the rendered dimensions. With neither set the
    picture renders at its natural scale; with one set the other follows the
    picture's aspect ratio; with both set it is forced into that box.

    Parameters
    ----------
    path : str
        Filesystem path to the file the element shows. Positional.
    width : float or None, optional
        Rendered width in cm, or ``None`` (default) to leave it free.
    height : float or None, optional
        Rendered height in cm, or ``None`` (default) to leave it free.
    pos, anchor, align, placement, z_order, id
        Keyword-only. See :class:`~mate.core.element.Element`.

    Attributes
    ----------
    path : str
        See ``path`` parameter.
    width : float or None
        Width constraint in cm, or ``None``.
    height : float or None
        Height constraint in cm, or ``None``.
    """

    def __init__(
        self,
        path: str,
        *,
        width: float | None = None,
        height: float | None = None,
        pos: VecLike | None = None,
        anchor: Anchor = "center",
        align: HAlign | None = None,
        placement: Placement = "fixed",
        z_order: float | None = None,
        id: IDKey | list[IDKey] | None = None,
    ) -> None:
        super().__init__(
            pos=pos,
            anchor=anchor,
            align=align,
            placement=placement,
            z_order=z_order,
            id=id,
        )
        self.path: str = path
        self.width: float | None = width
        self.height: float | None = height

    def set_width(self, width: float | None) -> Picture:
        """Set the rendered width constraint in cm, or ``None`` to leave it free.

        ``get_width`` reports the measured bbox width, not this constraint.
        Geometric mutator: invalidates the bbox cache of this element's tree.
        """
        self.width = width
        self._invalidate_tree()
        return self

    def set_height(self, height: float | None) -> Picture:
        """Set the rendered height constraint in cm, or ``None`` to leave it free.

        ``get_height`` reports the measured bbox height, not this constraint.
        Geometric mutator: invalidates the bbox cache of this element's tree.
        """
        self.height = height
        self._invalidate_tree()
        return self

    def _repr_fields(self) -> str:
        return f"path={self.path!r}"
