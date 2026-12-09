"""The cache directory: ``.mate_cache`` in the working directory.

It holds files a build regenerates, each under a name of its own. Deleting it
breaks nothing.
"""

from __future__ import annotations

from pathlib import Path

CACHE_DIR = Path(".mate_cache")
