"""Movie mode runs on the worker pool."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from shownamer import __main__ as cli
from shownamer import core, renamer


def test_movie_mode_looks_up_movies_concurrently(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    (tmp_path / "Inception.2010.1080p.mkv").touch()
    (tmp_path / "Memento.2000.720p.mkv").touch()

    metadata = {
        "Inception.2010.1080p": {"Title": "Inception", "Year": "2010"},
        "Memento.2000.720p": {"Title": "Memento", "Year": "2000"},
    }

    # INFO: both lookups must be in flight together. A sequential run never
    # reaches the second wait, so the barrier breaks and the run fails.
    barrier = threading.Barrier(2)

    def lookup(name: str, year: str | None, raw: str, args: Any) -> dict[str, str]:
        barrier.wait(timeout=2)
        return metadata[raw]

    monkeypatch.setattr(renamer, "resolve_movie_metadata", lookup)

    cli.main(
        [
            "--dir",
            str(tmp_path),
            "--movie",
            "--tmdb-api-key",
            "test-key",
            "--api-key",
            "test-key",
            "--dry-run",
            "--ext",
            "mkv",
        ]
    )

    output = capsys.readouterr().out

    # INFO: substring checks, because worker output order is not fixed.
    assert "[rename] 'Inception.2010.1080p.mkv' → 'Inception (2010).mkv'" in output
    assert "[rename] 'Memento.2000.720p.mkv' → 'Memento (2000).mkv'" in output
    assert output.count("[rename]") == 2


def test_movie_keys_resolve_once_before_the_pool(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    for number in range(3):
        (tmp_path / f"Movie{number}.2010.mkv").touch()

    key_threads: list[threading.Thread] = []
    lookup_threads: list[threading.Thread] = []

    def resolve_keys(args: Any) -> None:
        key_threads.append(threading.current_thread())

    def lookup(name: str, year: str | None, raw: str, args: Any) -> None:
        lookup_threads.append(threading.current_thread())

    monkeypatch.setattr(core, "resolve_movie_keys", resolve_keys)
    monkeypatch.setattr(renamer, "resolve_movie_metadata", lookup)

    cli.main(["--dir", str(tmp_path), "--movie", "--dry-run", "--ext", "mkv"])

    # INFO: the #19 guarantee: prompts happen once, on the main thread.
    assert key_threads == [threading.main_thread()]
    assert len(lookup_threads) == 3
    assert threading.main_thread() not in lookup_threads
