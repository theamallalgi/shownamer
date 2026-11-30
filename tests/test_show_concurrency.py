"""Show mode runs on the worker pool."""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from shownamer import __main__ as cli
from shownamer import api


def patch_lookups(
    monkeypatch: Any,
    on_search: Callable[[], object] | None = None,
) -> None:
    def search(name: str, media_type: str) -> dict[str, Any]:
        if on_search:
            on_search()

        return {"id": name, "name": name, "premiered": "2020-01-01"}

    monkeypatch.setattr(api, "search_media", search)
    monkeypatch.setattr(
        api,
        "get_episode_by_number",
        lambda show_id, season, episode: {"name": f"Episode {episode}"},
    )


def test_show_mode_looks_up_shows_concurrently(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    (tmp_path / "Alpha.S01E01.mkv").touch()
    (tmp_path / "Beta.S01E01.mkv").touch()

    # INFO: both lookups must be in flight together. A sequential run never
    # reaches the second wait, so the barrier breaks and the run fails.
    barrier = threading.Barrier(2)
    patch_lookups(monkeypatch, lambda: barrier.wait(timeout=2))

    cli.main(["--dir", str(tmp_path), "--dry-run", "--ext", "mkv"])

    output = capsys.readouterr().out

    # INFO: substring checks, because worker output order is not fixed.
    assert "[rename] 'Alpha.S01E01.mkv' → 'Alpha S01E01 - Episode 1.mkv'" in output
    assert "[rename] 'Beta.S01E01.mkv' → 'Beta S01E01 - Episode 1.mkv'" in output
    assert output.count("[rename]") == 2


def test_show_mode_renames_every_file(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    for show in ("Alpha", "Beta"):
        for number in range(1, 4):
            (tmp_path / f"{show}.S01E{number:02}.mkv").touch()

    patch_lookups(monkeypatch)

    cli.main(["--dir", str(tmp_path), "--dry-run", "--ext", "mkv"])

    output = capsys.readouterr().out

    for show in ("Alpha", "Beta"):
        for number in range(1, 4):
            assert (
                f"[rename] '{show}.S01E{number:02}.mkv' "
                f"→ '{show} S01E{number:02} - Episode {number}.mkv'"
            ) in output

    assert output.count("[rename]") == 6
