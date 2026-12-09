"""Typst's SVG pages made ready for one web page: video slots and shared definitions."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, NamedTuple, NoReturn

import typst

if TYPE_CHECKING:
    from ...elements.video import VideoSource

# The group Typst writes for a box labelled `<mate-video-K>`; it carries the
# transform of every enclosing rotation and scale.
_VIDEO_LABEL = 'data-typst-label="mate-video-'
_VIDEO_GROUP = re.compile(
    r'<g class="typst-group"(?: transform="[^"]*")? '
    r'data-typst-label="mate-video-(\d+)">'
)
_GROUP_TAG = re.compile(r"<g\b[^>]*?(/?)>|</g>")
_IMAGE_TAG = re.compile(r"<image\b[^>]*>")
_PREVIEW_IMAGE = re.compile(
    r'<image( transform="[^"]*")? xlink:href="data:[^"]*" '
    r'width="([^"]*)" height="([^"]*)" preserveAspectRatio="none"/>'
)
# A container of definitions; Typst closes every page with a few, one per
# kind (glyph symbols, clip paths, gradients, tilings, ...), each child
# keyed by an id hashed from its content.
_DEFINITIONS_OPEN = '<defs id="'
_DEFINITIONS_CLOSE = "</defs>"
_DEFINITION_OPEN = re.compile(r'<([A-Za-z]+)\b[^>]*?\bid="([^"]*)"[^>]*?(/?)>')
_EMBEDDED_IMAGE = re.compile(
    r'<image\b([^>]*?) xlink:href="(data:[^"]*)"([^>]*?) '
    r'preserveAspectRatio="none"([^>]*?)/>'
)


class SvgDeck(NamedTuple):
    """The SVG pages of a deck, the definitions they share, and their videos.

    Each page is an ``<svg>`` element whose references to glyphs,
    clip paths, gradients, tilings and embedded images resolve to
    ``definitions``: the children of one ``<defs>``, every definition once.
    A drawn video is followed by an empty ``<foreignObject>`` covering its
    preview exactly, a slot whose ``data-mate-video`` attribute is the index
    of the video's source in ``videos``. ``videos`` holds the source of
    every video with a slot, each once.
    """

    pages: list[str]
    definitions: str
    videos: list[VideoSource]


def svg_deck(pages: list[str], video_sources: list[VideoSource]) -> SvgDeck:
    """Return the :class:`SvgDeck` of the SVG ``pages`` Typst wrote for a deck.

    ``video_sources`` is the source of each ``<mate-video-K>`` label, entry
    ``K`` the one label ``K`` marks. The videos with a slot are numbered in
    the order of their first slot; a labelled video with no slot (hidden on
    every page) is left out of the deck. Every distinct embedded image is
    stored once, as a unit ``<symbol>`` each of its occurrences draws through
    a ``<use>`` with the image's transform and size. Every distinct
    definition is stored once and the per-page definition containers are
    removed.
    """
    definitions: dict[str, str] = {}
    images: dict[str, str] = {}
    # Label of each video with a slot -> the index its slots carry.
    slot_indices: dict[int, int] = {}

    def use_of_image(match: re.Match) -> str:
        before, payload, middle, after = match.groups()
        key = images.get(payload)
        if key is None:
            key = images[payload] = f"mate-image-{len(images)}"
        return f'<use xlink:href="#{key}"{before}{middle}{after}/>'

    deck_pages: list[str] = []
    for page in pages:
        if _VIDEO_LABEL in page:
            page = _with_video_slots(page, slot_indices)
        page = _EMBEDDED_IMAGE.sub(use_of_image, page)
        deck_pages.append(_without_definitions(page, definitions))
    image_symbols = "".join(
        f'<symbol id="{key}" overflow="visible"><image width="100%" height="100%" '
        f'preserveAspectRatio="none" xlink:href="{payload}"/></symbol>'
        for payload, key in images.items()
    )
    return SvgDeck(
        deck_pages,
        "".join(definitions.values()) + image_symbols,
        [video_sources[label] for label in slot_indices],
    )


def _without_definitions(page: str, definitions: dict[str, str]) -> str:
    """Return ``page`` without its definition containers.

    Each child of a container is added to ``definitions`` under its id, unless
    the id is there already. Raises :class:`RuntimeError` on a child with no
    id.
    """
    kept: list[str] = []
    position = 0
    start = page.find(_DEFINITIONS_OPEN)
    while start != -1:
        content = page.index(">", start) + 1
        end = page.index(_DEFINITIONS_CLOSE, content)
        child = page.find("<", content, end)
        while child != -1:
            opening = _DEFINITION_OPEN.match(page, child)
            if opening is None:
                _raise_unreadable(page[child : page.find(">", child) + 1])
            name, key, self_closing = opening.groups()
            if self_closing:
                child_end = opening.end()
            else:
                child_end = page.index(f"</{name}>", opening.end()) + len(name) + 3
            if key not in definitions:
                definitions[key] = page[child:child_end]
            child = page.find("<", child_end, end)
        kept.append(page[position:start])
        position = end + len(_DEFINITIONS_CLOSE)
        start = page.find(_DEFINITIONS_OPEN, position)
    kept.append(page[position:])
    return "".join(kept)


def _with_video_slots(page: str, slot_indices: dict[int, int]) -> str:
    """Return ``page`` with a slot after the preview of every drawn video.

    A video is a group labelled ``mate-video-K``; a drawn one holds its
    preview image, a hidden one holds none and gets no slot. The slot is an
    empty ``<foreignObject>`` with the image's transform and size and
    ``data-mate-video`` set to ``slot_indices[K]``, which a label met for the
    first time enters as the next index. Raises :class:`RuntimeError` when a
    label or its group is not in the form Typst writes it.
    """
    out: list[str] = []
    position = 0
    label = page.find(_VIDEO_LABEL)
    while label != -1:
        tag_start = page.rfind("<", 0, label)
        group = _VIDEO_GROUP.match(page, tag_start)
        if group is None:
            _raise_unreadable(page[tag_start : page.find(">", label) + 1])
        end = _group_end(page, group.end())
        if end is None:
            _raise_unreadable(group.group(0))
        images = list(_IMAGE_TAG.finditer(page, group.end(), end))
        if images:
            preview = _PREVIEW_IMAGE.fullmatch(images[0].group(0))
            if len(images) > 1 or preview is None:
                _raise_unreadable(group.group(0))
            transform, width, height = preview.groups()
            index = slot_indices.setdefault(int(group.group(1)), len(slot_indices))
            out.append(page[position : images[0].end()])
            out.append(
                f'<foreignObject{transform or ""} width="{width}" height="{height}" '
                f'data-mate-video="{index}"></foreignObject>'
            )
            position = images[0].end()
        label = page.find(_VIDEO_LABEL, end)
    out.append(page[position:])
    return "".join(out)


def _group_end(page: str, open_end: int) -> int | None:
    """Return the index of the ``</g>`` closing the group opened at ``open_end``.

    ``None`` when the page never closes it.
    """
    depth = 1
    for tag in _GROUP_TAG.finditer(page, open_end):
        if tag.group(0) == "</g>":
            depth -= 1
            if depth == 0:
                return tag.start()
        elif not tag.group(1):
            depth += 1
    return None


def _raise_unreadable(markup: str) -> NoReturn:
    """Raise the error for SVG markup not in the form Typst writes it."""
    raise RuntimeError(
        f"Typst (typst package {typst.__version__}) wrote SVG in a form mate does "
        f"not read:\n\n{markup}"
    )
