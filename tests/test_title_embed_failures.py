"""One bad embed must not abort the run: errors become a failed embed."""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from shownamer import titleEmbed

pytestmark = pytest.mark.skipif(
    os.name != "posix",
    reason="uses small sh scripts as fake tools",
)

# INFO: the fake ffmpeg prints a byte that is not valid UTF-8 to stderr, then
# writes its output file (the last argument) and succeeds.
FFMPEG = """printf '\\377' >&2
for last in "$@"; do :; done
printf new > "$last"
"""

# INFO: the fake mkvpropedit prints a byte that is not valid UTF-8 and succeeds.
MKVPROPEDIT = "printf '\\377'\nprintf '\\377' >&2\n"


@pytest.fixture
def fake_tools(monkeypatch: Any, tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()

    for name, body in (("ffmpeg", FFMPEG), ("mkvpropedit", MKVPROPEDIT)):
        tool = bin_dir / name
        tool.write_text(f"#!/bin/sh\n{body}")
        tool.chmod(0o755)

    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")


def make_media(tmp_path: Path, name: str) -> Path:
    media = tmp_path / name
    media.write_text("old")

    return media


def test_ffmpeg_output_that_is_not_utf8_is_ignored(
    fake_tools: None,
    tmp_path: Path,
) -> None:
    media = make_media(tmp_path, "a.avi")

    assert titleEmbed.embedTitle(media, "Title") is True
    assert media.read_text() == "new"


def test_mkvpropedit_output_that_is_not_utf8_is_ignored(
    fake_tools: None,
    tmp_path: Path,
) -> None:
    media = make_media(tmp_path, "a.mkv")

    assert titleEmbed.embedTitle(media, "Title") is True
    # INFO: the fake tool edits nothing, so the original content is untouched.
    assert media.read_text() == "old"


@pytest.mark.parametrize("name", ["a.avi", "a.mkv", "a.mp4"])
def test_title_with_a_null_byte_is_a_failed_embed(
    fake_tools: None,
    tmp_path: Path,
    name: str,
) -> None:
    media = make_media(tmp_path, name)

    assert titleEmbed.embedTitle(media, "bad\x00title") is False
    assert media.read_text() == "old"
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(["bin", name])


def test_failed_temp_cleanup_does_not_escape(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    media = make_media(tmp_path, "a.avi")

    def failing_ffmpeg(command: list[str], **kwargs: Any) -> Any:
        Path(command[-1]).write_text("partial")
        return SimpleNamespace(returncode=1)

    def denied(self: Path, missing_ok: bool = False) -> None:
        raise PermissionError("denied")

    monkeypatch.setattr(titleEmbed.subprocess, "run", failing_ffmpeg)
    monkeypatch.setattr(Path, "unlink", denied)

    assert titleEmbed._embedViaffmpeg(media, "Title") is False
    assert media.read_text() == "old"
