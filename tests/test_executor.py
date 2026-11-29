"""Applying planned renames on disk."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from shownamer import executor
from shownamer.planner import Planned


def make_args(tmp_path: Path, dry_run: bool = False) -> Any:
    return SimpleNamespace(dir=str(tmp_path), dry_run=dry_run)


def test_rename_moves_the_file(tmp_path: Path, capsys: Any) -> None:
    (tmp_path / "a.mkv").write_text("a")

    result = executor.execute_plan(
        Planned("a.mkv", "b.mkv", "rename"),
        make_args(tmp_path),
    )

    assert result == (str(tmp_path / "b.mkv"), True)
    assert (tmp_path / "b.mkv").read_text() == "a"
    assert not (tmp_path / "a.mkv").exists()
    assert capsys.readouterr().out == "[rename] 'a.mkv' → 'b.mkv'\n"


def test_dry_run_reports_without_moving(tmp_path: Path, capsys: Any) -> None:
    (tmp_path / "a.mkv").write_text("a")

    result = executor.execute_plan(
        Planned("a.mkv", "b.mkv", "rename"),
        make_args(tmp_path, dry_run=True),
    )

    assert result == (str(tmp_path / "b.mkv"), False)
    assert (tmp_path / "a.mkv").exists()
    assert not (tmp_path / "b.mkv").exists()
    assert capsys.readouterr().out == "[rename] 'a.mkv' → 'b.mkv'\n"


@pytest.mark.parametrize(
    ("planned", "message"),
    [
        (
            Planned("a.mkv", "a.mkv", "unchanged"),
            "[skip] 'a.mkv' already matches the target name.\n",
        ),
        (
            Planned("a.mkv", "b.mkv", "exists"),
            "[skip] 'b.mkv' already exists.\n",
        ),
        (
            Planned("a.mkv", "t.mkv", "collision", "w.mkv"),
            "[skip] 'a.mkv' would also become 't.mkv'; 'w.mkv' keeps it.\n",
        ),
    ],
    ids=["unchanged", "exists", "collision"],
)
def test_skipped_outcomes_leave_files_alone(
    tmp_path: Path,
    capsys: Any,
    planned: Planned,
    message: str,
) -> None:
    (tmp_path / "a.mkv").write_text("a")

    _, renamed = executor.execute_plan(planned, make_args(tmp_path))

    assert renamed is False
    assert (tmp_path / "a.mkv").read_text() == "a"
    assert capsys.readouterr().out == message


def test_target_created_after_planning_is_not_overwritten(
    tmp_path: Path,
    capsys: Any,
) -> None:
    (tmp_path / "a.mkv").write_text("a")
    (tmp_path / "b.mkv").write_text("other program")

    _, renamed = executor.execute_plan(
        Planned("a.mkv", "b.mkv", "rename"),
        make_args(tmp_path),
    )

    assert renamed is False
    assert (tmp_path / "a.mkv").read_text() == "a"
    assert (tmp_path / "b.mkv").read_text() == "other program"
    assert capsys.readouterr().out == "[skip] 'b.mkv' already exists.\n"


def test_failed_move_reports_the_error_and_keeps_the_file(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    (tmp_path / "a.mkv").write_text("a")

    def failing_move(source: str, destination: str) -> None:
        raise PermissionError("denied")

    monkeypatch.setattr(executor.shutil, "move", failing_move)

    result = executor.execute_plan(
        Planned("a.mkv", "b.mkv", "rename"),
        make_args(tmp_path),
    )

    assert result == (str(tmp_path / "b.mkv"), False)
    assert (tmp_path / "a.mkv").read_text() == "a"
    assert not (tmp_path / "b.mkv").exists()
    assert capsys.readouterr().out == (
        "[rename] 'a.mkv' → 'b.mkv'\n  → [!] Error renaming file: denied\n"
    )
