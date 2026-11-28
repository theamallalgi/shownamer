"""Filesystem execution tests."""

from __future__ import annotations

import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from typing import Any

from shownamer import executor


def test_concurrent_renames_never_overwrite(
    monkeypatch: Any,
    tmp_path: Any,
    capsys: Any,
) -> None:
    first = tmp_path / "Show.S01E01.1080p.mkv"
    second = tmp_path / "Show.S01E01.720p.mkv"
    first.write_text("first")
    second.write_text("second")

    real_move = shutil.move

    def slow_move(src: str, dst: str) -> Any:
        # INFO: widens the gap between the exists() check and the move, so an
        # unguarded check-then-move lets both workers through.
        time.sleep(0.05)
        return real_move(src, dst)

    monkeypatch.setattr(executor.shutil, "move", slow_move)

    args = SimpleNamespace(dir=str(tmp_path), dry_run=False)
    barrier = threading.Barrier(2)

    def rename(filename: str) -> tuple[str, bool]:
        barrier.wait(timeout=5)
        return executor.execute_rename(filename, "Show S01E01 - Pilot", args)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(rename, [first.name, second.name]))

    target = tmp_path / "Show S01E01 - Pilot.mkv"
    remaining = [path for path in (first, second) if path.exists()]

    # INFO: one file wins the target, the other stays untouched.
    assert sorted(renamed for _, renamed in results) == [False, True]
    assert len(remaining) == 1
    assert {target.read_text(), remaining[0].read_text()} == {"first", "second"}

    output = capsys.readouterr().out

    assert output.count("[rename]") == 1
    assert "already exists" in output
