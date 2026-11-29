"""ffmpeg title embedding replaces the file atomically."""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from shownamer import titleEmbed


def fake_ffmpeg(output: str, returncode: int = 0) -> Any:
    def run(command: list[str], **kwargs: Any) -> Any:
        # INFO: the last argument is the temporary output path.
        Path(command[-1]).write_text(output)
        return SimpleNamespace(returncode=returncode)

    return run


def names(directory: Path) -> list[str]:
    return sorted(path.name for path in directory.iterdir())


def test_success_replaces_content_and_leaves_no_temp_file(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    media = tmp_path / "a.mkv"
    media.write_text("old")
    monkeypatch.setattr(titleEmbed.subprocess, "run", fake_ffmpeg("new"))

    assert titleEmbed._embedViaffmpeg(media, "Title") is True
    assert media.read_text() == "new"
    assert names(tmp_path) == ["a.mkv"]


def test_ffmpeg_failure_keeps_the_original(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    media = tmp_path / "a.mkv"
    media.write_text("old")
    monkeypatch.setattr(
        titleEmbed.subprocess,
        "run",
        fake_ffmpeg("partial", returncode=1),
    )

    assert titleEmbed._embedViaffmpeg(media, "Title") is False
    assert media.read_text() == "old"
    assert names(tmp_path) == ["a.mkv"]


def test_original_still_exists_when_the_swap_happens(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    media = tmp_path / "a.mkv"
    media.write_text("old")
    monkeypatch.setattr(titleEmbed.subprocess, "run", fake_ffmpeg("new"))

    real_replace = os.replace
    original_present: list[bool] = []

    def spy(source: Any, destination: Any) -> None:
        original_present.append(Path(destination).exists())
        real_replace(source, destination)

    monkeypatch.setattr(os, "replace", spy)

    assert titleEmbed._embedViaffmpeg(media, "Title") is True
    # INFO: the old code deleted the original first and never called replace.
    assert original_present == [True]


def test_failed_swap_keeps_the_original_and_returns_false(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    media = tmp_path / "a.mkv"
    media.write_text("old")
    monkeypatch.setattr(titleEmbed.subprocess, "run", fake_ffmpeg("new"))

    def denied(source: Any, destination: Any) -> None:
        raise PermissionError("denied")

    # INFO: os.rename too, because the old code swapped with Path.rename.
    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", denied)
        patch.setattr(os, "rename", denied)

        result = titleEmbed._embedViaffmpeg(media, "Title")

    assert result is False
    assert media.read_text() == "old"
    assert names(tmp_path) == ["a.mkv"]
