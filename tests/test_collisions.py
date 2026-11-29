"""Colliding targets: previews match real runs and never depend on timing."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from shownamer import __main__ as cli
from shownamer import core

TARGET = "Same Show S01E01 - Episode 1.mkv"


def patch_lookups(monkeypatch: Any, slow_name: str | None = None) -> None:
    def search(name: str, media_type: str) -> dict[str, Any]:
        # INFO: delaying one lookup changes which worker finishes first.
        if name == slow_name:
            time.sleep(0.2)

        return {"id": 1, "name": "Same Show", "premiered": "2020-01-01"}

    monkeypatch.setattr(core.api, "search_media", search)
    monkeypatch.setattr(
        core.api,
        "get_episode_by_number",
        lambda show_id, season, episode: {"name": "Episode 1"},
    )


def test_dry_run_reports_collision_and_names_the_winner(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    (tmp_path / "Alpha.S01E01.mkv").touch()
    (tmp_path / "Beta.S01E01.mkv").touch()
    patch_lookups(monkeypatch, slow_name="Alpha")

    cli.main(["--dir", str(tmp_path), "--dry-run", "--ext", "mkv"])

    assert capsys.readouterr().out == (
        f"[rename] 'Alpha.S01E01.mkv' → '{TARGET}'\n"
        f"[skip] 'Beta.S01E01.mkv' would also become '{TARGET}'; "
        "'Alpha.S01E01.mkv' keeps it.\n"
    )


def test_real_run_winner_does_not_depend_on_lookup_timing(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    alpha = tmp_path / "Alpha.S01E01.mkv"
    beta = tmp_path / "Beta.S01E01.mkv"
    alpha.write_text("alpha")
    beta.write_text("beta")
    patch_lookups(monkeypatch, slow_name="Alpha")

    cli.main(["--dir", str(tmp_path), "--ext", "mkv"])

    assert (tmp_path / TARGET).read_text() == "alpha"
    assert not alpha.exists()
    assert beta.read_text() == "beta"


def test_dry_run_skips_an_existing_target(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    (tmp_path / "Alpha.S01E01.mkv").touch()
    (tmp_path / TARGET).touch()
    patch_lookups(monkeypatch)

    cli.main(["--dir", str(tmp_path), "--dry-run", "--ext", "mkv"])

    output = capsys.readouterr().out

    assert f"[skip] '{TARGET}' already exists.\n" in output
    assert "[rename]" not in output
