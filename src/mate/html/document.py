"""The HTML file of a deck: its SVG pages, the viewer, and the videos they play."""

from __future__ import annotations

import base64
import html
import json
import mimetypes
import os
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import quote

if TYPE_CHECKING:
    from ..backends.typst.svg import SvgAnimation
    from ..elements.video import VideoSource

_ASSETS_DIR = Path(__file__).resolve().parent
# Bytes of video encoded per write: a multiple of 3, whose base64 chunks join
# without padding into the base64 of the whole file.
_BASE64_CHUNK = 3 * 2**20


def write_html(
    path: Path,
    title: str,
    canvas: tuple[float, float],
    pages: list[str],
    page_slides: list[int],
    definitions: str,
    videos: list[VideoSource],
    animations: list[SvgAnimation],
) -> None:
    """Write the deck as one self-contained HTML file at ``path``.

    The file holds every page, ``viewer.js`` and ``viewer.css``, and one
    ``<video>`` per entry of ``videos``. The viewer shows one page at a time,
    scaled to the window at the aspect ratio of ``canvas``, and plays each
    video in the slots of the page shown; a video shown on the page before,
    of the same slide, keeps playing. A page with an entry in ``animations``
    plays it when shown after the page before it. The bytes of each embedded video file
    are stored once in the file, as a base64 ``data:`` URL in an attribute
    of an element after the viewer, shared by every ``<video>`` of the file;
    a referenced video is a path relative to the directory of ``path``.
    Raises :class:`ValueError` before writing when a video file's extension
    does not name a video type.

    Parameters
    ----------
    path : Path
        Where the file is written.
    title : str
        The document title.
    canvas : tuple of float
        The page width and height, in any one unit.
    pages : list of str
        One ``<svg>`` element per page; a ``<foreignObject>`` carrying
        ``data-mate-video="K"`` is a slot of video ``K``.
    page_slides : list of int
        The index of the slide each page belongs to.
    definitions : str
        The ``<defs>`` children every page references.
    videos : list of VideoSource
        The source of each video, entry ``K`` the one its slots name.
    animations : list of SvgAnimation
        The animation of each page that plays one; a group labelled
        ``mate-animation-K`` is the one piece ``K`` moves and redraws.
    """
    media_types = {source.path: _video_media_type(source.path) for source in videos}
    # Index of the payload element of each embedded video file.
    payloads: dict[str, int] = {}
    for source in videos:
        if source.embed:
            payloads.setdefault(source.path, len(payloads))
    width, height = canvas
    with path.open("wb") as file:

        def write(text: str) -> None:
            file.write(text.encode("utf-8"))

        write(
            "<!DOCTYPE html>\n<html>\n<head>\n<meta charset=\"utf-8\">\n"
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{html.escape(title)}</title>\n"
            f"<style>\n{(_ASSETS_DIR / 'viewer.css').read_text(encoding='utf-8')}"
            "</style>\n</head>\n"
            f'<body style="--mate-aspect-ratio: {width / height}">\n'
            '<svg class="mate-definitions" aria-hidden="true"><defs>'
        )
        write(definitions)
        write("</defs></svg>\n")
        for page, slide in zip(pages, page_slides):
            write(f'<div class="mate-page" data-slide="{slide}" hidden>{page}</div>\n')
        write('<div class="mate-videos" hidden>\n')
        for index, source in enumerate(videos):
            write(_video_tag(index, source, path, payloads.get(source.path)) + "\n")
        write(
            '</div>\n<script type="application/json" id="mate-animations">'
            f"{_animations_json(animations)}</script>\n<script>\n"
            f"{(_ASSETS_DIR / 'viewer.js').read_text(encoding='utf-8')}"
            "</script>\n"
        )
        for video_path, index in payloads.items():
            write(
                f'<div id="mate-video-file-{index}" hidden '
                f'data-src="data:{media_types[video_path]};base64,'
            )
            with open(video_path, "rb") as video:
                while chunk := video.read(_BASE64_CHUNK):
                    file.write(base64.b64encode(chunk))
            write('"></div>\n')
        write("</body>\n</html>\n")


def _animations_json(animations: list[SvgAnimation]) -> str:
    """Return ``animations`` as the JSON the viewer reads, safe inside a ``<script>``.

    One object per animation: its ``page`` index, its ``duration`` in
    milliseconds and its ``pieces``, each with the ``label`` of its group, a
    ``[dx, dy, opacity, content]`` row per sample in ``frames``, the
    markups those rows index in ``contents``, and the ``center`` a piece
    whose rows end in ``angle, scale`` turns and scales about.
    """
    data = [
        {
            "page": animation.page,
            "duration": round(animation.duration * 1000),
            "pieces": [
                {
                    "label": piece.label,
                    "frames": piece.frames,
                    "contents": piece.contents,
                    "center": piece.center,
                }
                for piece in animation.pieces
            ],
        }
        for animation in animations
    ]
    return json.dumps(data, separators=(",", ":")).replace("</", "<\\/")


def _video_media_type(path: str) -> str:
    """Return the media type of the video file at ``path``, read from its extension.

    Raises :class:`ValueError` when the extension does not name a video type.
    """
    media_type, _ = mimetypes.guess_type(path)
    if media_type is None or not media_type.startswith("video/"):
        raise ValueError(
            f"Video: {path!r} cannot play in the HTML output: its extension "
            f"does not name a video type (guessed: {media_type or 'none'}). "
            "Use a video file such as .mp4 or .webm."
        )
    return media_type


def _video_tag(
    index: int, source: VideoSource, path: Path, payload: int | None
) -> str:
    """Return the ``<video>`` element of video ``index``.

    A referenced video's ``src`` is its file's path relative to the directory
    of ``path``, the HTML file; an embedded one has none, and its
    ``data-payload`` is the id of payload element ``payload``, which holds
    its file's bytes and which the viewer loads. ``data-autoplay`` marks a
    video the viewer starts when its page shows.
    """
    attributes = [f'id="mate-video-{index}"']
    if source.embed:
        attributes.append(f'data-payload="mate-video-file-{payload}"')
    else:
        relative = os.path.relpath(source.path, path.resolve().parent)
        attributes.append(f'src="{quote(Path(relative).as_posix())}"')
    for name, on in [
        ("data-autoplay", source.autoplay),
        ("loop", source.loop),
        ("muted", source.muted),
        ("controls", source.controls),
    ]:
        if on:
            attributes.append(name)
    return f'<video {" ".join(attributes)} playsinline preload="metadata"></video>'
