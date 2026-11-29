# titleembed.py - does embed have two e's or is it the d's? bah!  # noqa: N999
# XXX: to tweak - perf

import contextlib
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from mutagen import MutagenError


def buildShowTitle(name: str, season: int, episode: int, title: str) -> str:
    return f"S{season:02}xE{episode:02} - {title}"


def buildMovieTitle(name: str, year: str) -> str:
    return f"{name} ({year})"


def _embedViaffmpeg(filePath: Path, titleStr: str) -> bool:
    tmpPath = filePath.with_name(filePath.stem + ".sntmp" + filePath.suffix)
    try:
        result = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(filePath),
                # INFO: without -map 0 ffmpeg keeps one video, one audio and
                # one subtitle stream and drops attachments. A stream that
                # cannot be copied makes ffmpeg fail, which keeps the original.
                "-map",
                "0",
                "-metadata",
                f"title={titleStr}",
                "-codec",
                "copy",
                str(tmpPath),
            ],
            # INFO: the output is never read. DEVNULL avoids pipes and
            # decoding, so output that is not UTF-8 (for example a file name in
            # an error message) cannot raise UnicodeDecodeError.
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if result.returncode == 0:
            # INFO: one atomic step. The original stays in place until the
            # new file replaces it, so a failure here cannot lose it.
            os.replace(tmpPath, filePath)
            return True
    except (OSError, ValueError):
        # INFO: ffmpeg is missing or cannot run, the swap failed, or the title
        # cannot be passed as an argument (an embedded null byte raises
        # ValueError). The original is untouched and the caller sees a failed
        # embed.
        pass
    finally:
        with contextlib.suppress(OSError):
            tmpPath.unlink(missing_ok=True)
    return False


def _embedViaMutagen(filePath: Path, titleStr: str) -> bool:
    try:
        from mutagen.mp4 import MP4
    except ImportError:
        return False

    try:
        tags: Any = MP4(str(filePath))
        tags["\xa9nam"] = [titleStr]
        tags.save()
        return True
    except (OSError, ValueError, KeyError, MutagenError):
        return False


def _embedViaMkvpropedit(filePath: Path, titleStr: str) -> bool:
    # INFO: edits the Matroska header in place, so a multi-gigabyte file takes
    # milliseconds and needs no temporary copy. Any failure returns False and
    # the caller falls back to the ffmpeg remux.
    tool = shutil.which("mkvpropedit")

    if tool is None:
        return False

    try:
        result = subprocess.run(
            [
                tool,
                str(filePath),
                "--edit",
                "info",
                "--set",
                f"title={titleStr}",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except (OSError, ValueError):
        return False

    return result.returncode == 0


def embedTitle(filePath: Path, titleStr: str) -> bool:
    ext = filePath.suffix.lower()
    if ext in (".mp4", ".m4v", ".mov"):
        return _embedViaMutagen(filePath, titleStr) or _embedViaffmpeg(
            filePath, titleStr
        )
    if ext in (".mkv", ".mka"):
        return _embedViaMkvpropedit(filePath, titleStr) or _embedViaffmpeg(
            filePath, titleStr
        )
    return _embedViaffmpeg(filePath, titleStr)
