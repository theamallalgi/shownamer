"""Matroska files try mkvpropedit first and fall back to the ffmpeg remux."""

from __future__ import annotations

import shutil
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from shownamer import titleEmbed


def make_run(
    commands: list[list[str]],
    mkv_returncode: int = 0,
    mkv_error: OSError | None = None,
) -> Any:
    def run(command: list[str], **kwargs: Any) -> Any:
        commands.append(command)

        if command[0] == "ffmpeg":
            Path(command[-1]).write_text("new")
            return SimpleNamespace(returncode=0)

        if mkv_error is not None:
            raise mkv_error

        return SimpleNamespace(returncode=mkv_returncode)

    return run


def with_tool(monkeypatch: Any) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: f"/usr/bin/{name}")


@pytest.mark.parametrize("suffix", [".mkv", ".MKV", ".mka"])
def test_matroska_files_use_mkvpropedit(
    monkeypatch: Any,
    tmp_path: Path,
    suffix: str,
) -> None:
    media = tmp_path / f"a{suffix}"
    media.write_text("old")
    commands: list[list[str]] = []
    with_tool(monkeypatch)
    monkeypatch.setattr(titleEmbed.subprocess, "run", make_run(commands))

    assert titleEmbed.embedTitle(media, "Title") is True
    assert commands == [
        [
            "/usr/bin/mkvpropedit",
            str(media),
            "--edit",
            "info",
            "--set",
            "title=Title",
        ]
    ]
    assert media.read_text() == "old"


@pytest.mark.parametrize("suffix", [".avi", ".ts"])
def test_other_containers_skip_mkvpropedit(
    monkeypatch: Any,
    tmp_path: Path,
    suffix: str,
) -> None:
    media = tmp_path / f"a{suffix}"
    media.write_text("old")
    commands: list[list[str]] = []
    with_tool(monkeypatch)
    monkeypatch.setattr(titleEmbed.subprocess, "run", make_run(commands))

    assert titleEmbed.embedTitle(media, "Title") is True
    assert [command[0] for command in commands] == ["ffmpeg"]


def test_missing_tool_falls_back_to_ffmpeg(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    media = tmp_path / "a.mkv"
    media.write_text("old")
    commands: list[list[str]] = []
    monkeypatch.setattr(shutil, "which", lambda name: None)
    monkeypatch.setattr(titleEmbed.subprocess, "run", make_run(commands))

    assert titleEmbed.embedTitle(media, "Title") is True
    assert [command[0] for command in commands] == ["ffmpeg"]
    assert media.read_text() == "new"


def test_failed_edit_falls_back_to_ffmpeg(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    media = tmp_path / "a.mkv"
    media.write_text("old")
    commands: list[list[str]] = []
    with_tool(monkeypatch)
    monkeypatch.setattr(
        titleEmbed.subprocess,
        "run",
        make_run(commands, mkv_returncode=2),
    )

    assert titleEmbed.embedTitle(media, "Title") is True
    assert [command[0] for command in commands] == [
        "/usr/bin/mkvpropedit",
        "ffmpeg",
    ]
    assert media.read_text() == "new"


def test_tool_that_cannot_start_falls_back_to_ffmpeg(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    media = tmp_path / "a.mkv"
    media.write_text("old")
    commands: list[list[str]] = []
    with_tool(monkeypatch)
    monkeypatch.setattr(
        titleEmbed.subprocess,
        "run",
        make_run(commands, mkv_error=PermissionError("denied")),
    )

    assert titleEmbed.embedTitle(media, "Title") is True
    assert [command[0] for command in commands] == [
        "/usr/bin/mkvpropedit",
        "ffmpeg",
    ]
    assert media.read_text() == "new"
