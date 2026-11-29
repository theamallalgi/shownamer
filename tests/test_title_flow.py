"""Where --title embeds after a rename succeeds or fails."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from shownamer import __main__ as cli
from shownamer import core, executor

SOURCE = "Doctor.Who.S01E01.1080p.mkv"
TARGET = "Doctor Who S01E01 - Rose.mkv"
TITLE = "S01xE01 - Rose"


def patch_pipeline(monkeypatch: Any) -> list[tuple[Path, str]]:
    monkeypatch.setattr(
        core.api,
        "search_media",
        lambda name, media_type: {
            "id": 82,
            "name": "Doctor Who",
            "premiered": "2005-03-26",
        },
    )
    monkeypatch.setattr(
        core.api,
        "get_episode_by_number",
        lambda show_id, season, episode: {"name": "Rose"},
    )

    calls: list[tuple[Path, str]] = []

    def embed(path: Path, title: str) -> bool:
        calls.append((path, title))
        return True

    monkeypatch.setattr(core.titleEmbed, "embedTitle", embed)

    return calls


def test_title_goes_into_the_original_file_when_the_move_fails(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    source = tmp_path / SOURCE
    source.write_text("media")
    calls = patch_pipeline(monkeypatch)

    def failing_move(src: str, dst: str) -> None:
        raise PermissionError("denied")

    monkeypatch.setattr(executor.shutil, "move", failing_move)

    cli.main(["--dir", str(tmp_path), "--title", "--ext", "mkv"])

    assert capsys.readouterr().out == (
        f"[rename] '{SOURCE}' → '{TARGET}'\n  → [!] Error renaming file: denied\n"
    )
    assert calls == [(source, TITLE)]
    assert source.read_text() == "media"


def test_title_goes_into_the_renamed_file_when_the_move_works(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    (tmp_path / SOURCE).write_text("media")
    calls = patch_pipeline(monkeypatch)

    cli.main(["--dir", str(tmp_path), "--title", "--ext", "mkv"])

    assert capsys.readouterr().out == f"[rename] '{SOURCE}' → '{TARGET}'\n"
    assert calls == [(tmp_path / TARGET, TITLE)]
    assert not (tmp_path / SOURCE).exists()
