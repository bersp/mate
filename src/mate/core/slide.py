from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Iterator

from ..log import logger
from .animation import AnimationSamples, PageAnimation
from .element import Element

if TYPE_CHECKING:
    from ..elements.group import Group
    from ..elements.text import Text


@dataclass
class Snapshot:
    """One compiled page of a :class:`Slide`: its rendered placements in draw
    order, and the animation it plays when shown after the page before it."""

    placements: list[str]
    animation: PageAnimation | None = None


class Slide:
    """A single authored unit of a :class:`Presentation`.

    A slide is a sequence of reveal *steps*. Content is appended to the current
    step; :meth:`pause` opens a new one. :meth:`Presentation.end_slide` seals the
    slide into one :class:`Snapshot` per cumulative step, so a slide with a
    ``pause`` compiles to several pages that reveal more content each.

    Attributes
    ----------
    title, subtitle : str | None
        The slide's title and subtitle text; :meth:`Presentation.add_title`
        turns the title string into a rendered ``Text``.
    title_text : Text | None
        The ``Text`` the title is set in, the one ``title.fit`` shrinks.
        ``None`` leaves that to the first ``Text`` the ``title`` region
        stacks.
    title_group : Group | None
        The group :meth:`Presentation.add_title` returned for the title of a
        slide built from a deck; ``None`` on any other slide.
    is_cover : bool
        ``True`` for a generated cover page.
    counted : bool
        Whether the slide takes a number: a counted slide advances the slide
        counter and carries the footer. A cover is not counted unless asked.
    number : int | None
        The slide's number, the counter's value while the slide is open;
        ``None`` on an uncounted slide.
    background : Element | None
        The element drawn behind the slide's content, or ``None``.
    steps : list[list[Element]]
        Root elements grouped by reveal step; elements with
        ``placement != "fixed"`` are skipped at render time.
    animations : list[AnimationSamples]
        The sampled states of each root an animation changes, filled when the
        slide's edits are resolved and dropped once the slide is sealed.
    snapshots : list[Snapshot]
        The sealed pages, filled by :meth:`Presentation.end_slide`. Empty until
        the slide is sealed.
    """

    def __init__(
        self,
        title: str | None = None,
        subtitle: str | None = None,
        is_cover: bool = False,
        counted: bool | None = None,
    ) -> None:
        self.title: str | None = title
        self.subtitle: str | None = subtitle
        self.title_text: Text | None = None
        self.title_group: Group | None = None
        self.is_cover: bool = is_cover
        self.counted: bool = (not is_cover) if counted is None else counted
        self.number: int | None = None
        self.background: Element | None = None
        self.steps: list[list[Element]] = [[]]
        self.replaced: list[tuple[int, Element]] = []
        # (step, element, stand-in): from `step` on, `stand-in` is drawn in
        # the place `element` holds in the draw order. The latest stand-in of
        # an element is the one drawn.
        self.stand_ins: list[tuple[int, Element, Element]] = []
        self.reveals: list[tuple[int, Element]] = []
        self.animations: list[AnimationSamples] = []
        self.snapshots: list[Snapshot] = []

    @property
    def is_sealed(self) -> bool:
        return bool(self.snapshots)

    def add(self, element: Element) -> Element:
        """Append ``element`` to the current reveal step and return it (for chaining).

        Any ``Text`` carrying ``||`` reveal segments anywhere in ``element``'s
        subtree (the text may be wrapped in a ``Group``, as a bullet item is)
        opens one reveal step per segment after the first and registers each
        later segment's nodes in :attr:`reveals`. The tail reveals across steps
        while holding its layout space from the start.
        """
        self.steps[-1].append(element)
        self._register_reveals(element)
        logger.debug(
            rf"[yellow]SLIDE ADD ::[/yellow] {element!r}",
            extra={"markup": True, "highlighter": None},
        )
        return element

    def _register_reveals(self, element: Element) -> None:
        """Open reveal steps for every ``||`` segment in ``element``'s subtree."""
        by_offset: dict[int, list[Element]] = {}
        stack = [element]
        while stack:
            node = stack.pop()
            segments = getattr(node, "reveal_segments", None)
            if segments:
                for offset, nodes in enumerate(segments):
                    if offset:
                        by_offset.setdefault(offset, []).extend(nodes)
            stack.extend(node.children)
        if not by_offset:
            return
        base = len(self.steps) - 1
        for offset in sorted(by_offset):
            self.pause()
            for node in by_offset[offset]:
                self.reveals.append((base + offset, node))

    def pause(self) -> None:
        """Open a new reveal step; subsequent content lands on a later page."""
        self.steps.append([])

    def reveal_states(self) -> Iterator[tuple[list[Element], set[int]]]:
        """Yield ``(roots, hidden_ids)`` for each reveal step.

        ``roots`` is the cumulative root elements visible at step ``k``: an
        element with a stand-in in :attr:`stand_ins` at a step ``j <= k`` gives
        its place among them to the latest such stand-in, which may have one
        of its own,
        and an element marked in :attr:`replaced` at step ``j`` is dropped,
        stand-ins included, from every step ``k >= j``.

        ``hidden_ids`` are the ``id()`` of the nodes registered in
        :attr:`reveals` whose reveal step has not yet arrived (``r > k``), and
        of every node below them; the renderer keeps them in the layout and
        draws them hidden, holding a ``||`` tail's space before it appears.
        """
        reveal_subtrees: list[tuple[int, list[int]]] = []
        for r, el in self.reveals:
            ids: list[int] = []
            stack = [el]
            while stack:
                node = stack.pop()
                ids.append(id(node))
                stack.extend(node.children)
            reveal_subtrees.append((r, ids))
        revealed: list[Element] = []
        for k, step in enumerate(self.steps):
            revealed = revealed + step
            stand_in = {
                id(el): new
                for j, el, new in sorted(self.stand_ins, key=lambda entry: entry[0])
                if j <= k
            }
            dropped = {id(el) for j, el in self.replaced if j <= k}
            roots = []
            for el in revealed:
                while id(el) not in dropped and id(el) in stand_in:
                    el = stand_in[id(el)]
                if id(el) not in dropped:
                    roots.append(el)
            hidden = {node_id for r, ids in reveal_subtrees if r > k for node_id in ids}
            yield roots, hidden
