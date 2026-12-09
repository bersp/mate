from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path
from typing import NamedTuple

from ..cache import CACHE_DIR
from ..config import config
from ..core.element import Anchor, HAlign, Placement
from ..core.registry import IDKey
from ..core.vec import VecLike
from .picture import Picture

# First frames extracted from videos given no preview, one JPEG per video file.
_PREVIEW_DIR = CACHE_DIR / "previews"
# The ffmpeg options writing a video's first frame as a JPEG of square pixels,
# scaled to the width the video's sample aspect ratio displays it at; a video
# that declares no sample aspect ratio keeps its stored width.
_FIRST_FRAME_OPTIONS = [
    "-vf", "scale=round(iw*sar):ih,setsar=1",
    "-frames:v", "1", "-q:v", "2", "-update", "1",
]


def _first_frame_preview(path: str) -> str:
    """Return the path of a JPEG holding the first frame of the video at ``path``.

    The frame shows the video at the aspect ratio it displays at. It lives in
    ``.mate_cache/previews/`` under a name hashed from the video's resolved
    path, size and mtime and the extraction options: a frame not on disk is
    extracted with ffmpeg, and a later call for the same unchanged file finds
    it there and runs no subprocess. The frame is written to a temporary name
    in the same directory and moved into place; an extraction that ends
    before the move removes the temporary file. Raises :class:`RuntimeError`
    when ffmpeg is not on ``PATH`` or fails on the file.
    """
    file = Path(path).resolve()
    stat = file.stat()
    key = hashlib.sha256(
        "\0".join(
            [str(file), str(stat.st_size), str(stat.st_mtime_ns), *_FIRST_FRAME_OPTIONS]
        ).encode("utf-8")
    ).hexdigest()
    preview = _PREVIEW_DIR / f"{key}.jpg"
    if preview.is_file():
        return str(preview)
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError(
            f"Video: ffmpeg is needed to extract the first frame of {path!r} as "
            "its preview and is not on PATH. Install ffmpeg, or pass "
            "preview='<image file>'."
        )
    import subprocess

    _PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    partial = _PREVIEW_DIR / f"{key}.{os.getpid()}.partial.jpg"
    try:
        result = subprocess.run(
            [
                ffmpeg, "-v", "error", "-y", "-i", str(file),
                *_FIRST_FRAME_OPTIONS, str(partial),
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0 or not partial.is_file():
            raise RuntimeError(
                f"Video: ffmpeg could not extract the first frame of {path!r}. "
                "Check that it is a video file, or pass preview='<image file>'.\n"
                f"ffmpeg error: {result.stderr.strip() or 'no frame written'}"
            )
        os.replace(partial, preview)
    finally:
        partial.unlink(missing_ok=True)
    return str(preview)


class VideoSource(NamedTuple):
    """What an output that plays a :class:`Video` plays: the file and how.

    ``path`` is the resolved path of the video file; the other fields are the
    video's playback options. Videos with equal sources play as one.
    """

    path: str
    autoplay: bool
    loop: bool
    muted: bool
    controls: bool
    embed: bool


class Video(Picture):
    """Video loaded from a file, drawn as a still preview image.

    Wherever the video cannot play the element is its ``preview``: layout,
    measuring and every static output draw that image. ``width`` and
    ``height`` are the rendered dimensions; with neither set the preview
    renders at its natural scale, with one set the other follows the
    preview's aspect ratio, and with both set it is forced into that box.

    ``autoplay``, ``loop``, ``muted``, ``controls`` and ``embed`` set how the
    video plays in an output that plays it; the element carries them.

    Parameters
    ----------
    path : str
        Filesystem path to the video file. Positional.
    preview : str or None, optional
        Filesystem path to the still image drawn in place of the video.
        ``None`` (default) draws the video's first frame, extracted with
        ffmpeg and cached under ``.mate_cache/previews/``.
    width : float or None, optional
        Rendered width in cm, or ``None`` (default) to leave it free.
    height : float or None, optional
        Rendered height in cm, or ``None`` (default) to leave it free.
    autoplay : bool or None, optional
        Start playing when the slide shows. ``None`` reads ``video.autoplay``.
    loop : bool or None, optional
        Restart at the end. ``None`` reads ``video.loop``.
    muted : bool or None, optional
        Play without sound. ``None`` reads ``video.muted``.
    controls : bool or None, optional
        Show the player controls. ``None`` reads ``video.controls``.
    embed : bool or None, optional
        Store the video inside the HTML file (``True``) or reference it by a
        path relative to the HTML file (``False``). ``None`` reads
        ``video.embed``.
    pos, anchor, align, placement, z_order, id
        Keyword-only. See :class:`~mate.core.element.Element`.

    Attributes
    ----------
    path : str
        See ``path`` parameter.
    preview : str
        Filesystem path to the still image the element draws: the
        ``preview`` parameter, or the cached first frame.
    width : float or None
        Width constraint in cm, or ``None``.
    height : float or None
        Height constraint in cm, or ``None``.
    autoplay, loop, muted, controls, embed : bool
        The resolved value of the parameter carrying the same name.
    """

    def __init__(
        self,
        path: str,
        *,
        preview: str | None = None,
        width: float | None = None,
        height: float | None = None,
        autoplay: bool | None = None,
        loop: bool | None = None,
        muted: bool | None = None,
        controls: bool | None = None,
        embed: bool | None = None,
        pos: VecLike | None = None,
        anchor: Anchor = "center",
        align: HAlign | None = None,
        placement: Placement = "fixed",
        z_order: float | None = None,
        id: IDKey | list[IDKey] | None = None,
    ) -> None:
        if not Path(path).is_file():
            raise ValueError(f"Video: no such file: {path!r}")
        if preview is None:
            preview = _first_frame_preview(path)
        elif not Path(preview).is_file():
            raise ValueError(
                f"Video: no such preview file: {preview!r} (for {path!r})"
            )
        super().__init__(
            path,
            width=width,
            height=height,
            pos=pos,
            anchor=anchor,
            align=align,
            placement=placement,
            z_order=z_order,
            id=id,
        )
        self.preview: str = preview
        self.autoplay: bool = (
            config.get("video.autoplay") if autoplay is None else autoplay
        )
        self.loop: bool = config.get("video.loop") if loop is None else loop
        self.muted: bool = config.get("video.muted") if muted is None else muted
        self.controls: bool = (
            config.get("video.controls") if controls is None else controls
        )
        self.embed: bool = config.get("video.embed") if embed is None else embed

    def get_source(self) -> VideoSource:
        """Return the :class:`VideoSource` this video plays."""
        return VideoSource(
            str(Path(self.path).resolve()),
            self.autoplay,
            self.loop,
            self.muted,
            self.controls,
            self.embed,
        )
