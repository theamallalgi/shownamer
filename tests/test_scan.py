"""Directory scanning: only regular files with a scanned extension."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest

from shownamer import __main__ as cli
from shownamer import api
from shownamer.report import list_detected_media
from shownamer.scan import scan_directory


def test_scan_matches_extensions_case_insensitively(tmp_path: Path) -> None:
    (tmp_path / "a.MKV").touch()
    (tmp_path / "b.mp4").touch()
    (tmp_path / "c.txt").touch()
    (tmp_path / "mkv").touch()

    found = scan_directory(str(tmp_path), ["mkv", "MP4"])

    assert sorted(found) == ["a.MKV", "b.mp4"]


def test_scan_skips_directories_with_media_extension(tmp_path: Path) -> None:
    (tmp_path / "folder.mkv").mkdir()
    (tmp_path / "real.mkv").touch()

    assert scan_directory(str(tmp_path), ["mkv"]) == ["real.mkv"]


def test_scan_skips_broken_symlinks(tmp_path: Path) -> None:
    (tmp_path / "gone.mkv").symlink_to(tmp_path / "missing.mkv")
    (tmp_path / "real.mkv").touch()

    assert scan_directory(str(tmp_path), ["mkv"]) == ["real.mkv"]


def test_name_listing_skips_directories(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    monkeypatch.setattr(
        api,
        "search_media",
        lambda name, media_type: {"id": 1, "name": name},
    )
    monkeypatch.setattr(api, "get_show_episodes", lambda show_id: [])
    monkeypatch.setattr(api, "get_show_cast", lambda show_id: [])

    (tmp_path / "Doctor.Who.S01E01.mkv").touch()
    (tmp_path / "Breaking.Bad.S01E01.mkv").mkdir()

    list_detected_media(str(tmp_path), ["mkv"])
    out = capsys.readouterr().out

    assert "Show Name: Doctor Who" in out
    assert "Breaking Bad" not in out


@pytest.mark.parametrize("extra", [[], ["--name"]])
@pytest.mark.parametrize("kind", ["missing", "file"])
def test_bad_dir_reports_error_and_exits(
    tmp_path: Path,
    capsys: Any,
    kind: str,
    extra: list[str],
) -> None:
    target = tmp_path / "target"

    if kind == "file":
        target.touch()

    with pytest.raises(SystemExit) as exit_info:
        cli.main(["--dir", str(target), *extra])

    captured = capsys.readouterr()

    assert exit_info.value.code == 1
    assert captured.err == f"[!] Not a directory: {target}\n"
    assert captured.out == ""


@pytest.mark.skipif(
    os.name != "posix" or os.geteuid() == 0,
    reason="needs POSIX permissions and a non-root user",
)
@pytest.mark.parametrize("extra", [[], ["--name"]])
def test_unreadable_dir_reports_error_and_exits(
    tmp_path: Path,
    capsys: Any,
    extra: list[str],
) -> None:
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o000)

    try:
        with pytest.raises(SystemExit) as exit_info:
            cli.main(["--dir", str(locked), *extra])
    finally:
        locked.chmod(0o700)

    captured = capsys.readouterr()

    assert exit_info.value.code == 1
    assert captured.err == f"[!] Cannot read directory: {locked}\n"
    assert captured.out == ""
