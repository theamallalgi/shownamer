"""Rename planning: deterministic outcomes for colliding targets."""

from __future__ import annotations

from itertools import permutations

from shownamer.planner import Planned, plan_renames


def nothing_exists(name: str) -> bool:
    return False


def test_plain_rename_is_planned() -> None:
    plan = plan_renames([("a.mkv", "A.mkv")], nothing_exists)

    assert plan == [Planned("a.mkv", "A.mkv", "rename")]


def test_unchanged_name_is_reported() -> None:
    plan = plan_renames([("a.mkv", "a.mkv")], {"a.mkv"}.__contains__)

    assert plan == [Planned("a.mkv", "a.mkv", "unchanged")]


def test_existing_target_is_skipped() -> None:
    plan = plan_renames([("a.mkv", "T.mkv")], {"T.mkv"}.__contains__)

    assert plan == [Planned("a.mkv", "T.mkv", "exists")]


def test_collision_goes_to_first_source_in_sorted_order() -> None:
    plan = plan_renames(
        [("b.720p.mkv", "T.mkv"), ("a.1080p.mkv", "T.mkv"), ("c.mkv", "T.mkv")],
        nothing_exists,
    )

    assert plan == [
        Planned("a.1080p.mkv", "T.mkv", "rename"),
        Planned("b.720p.mkv", "T.mkv", "collision", "a.1080p.mkv"),
        Planned("c.mkv", "T.mkv", "collision", "a.1080p.mkv"),
    ]


def test_plan_does_not_depend_on_input_order() -> None:
    renames = [
        ("a.mkv", "T.mkv"),
        ("b.mkv", "T.mkv"),
        ("c.mkv", "U.mkv"),
        ("d.mkv", "d.mkv"),
    ]
    expected = plan_renames(renames, {"d.mkv"}.__contains__)

    for order in permutations(renames):
        assert plan_renames(order, {"d.mkv"}.__contains__) == expected


def test_chain_is_decided_by_disk_state_not_by_order() -> None:
    plan = plan_renames(
        [("b.mkv", "c.mkv"), ("a.mkv", "b.mkv")],
        {"a.mkv", "b.mkv"}.__contains__,
    )

    assert plan == [
        Planned("a.mkv", "b.mkv", "exists"),
        Planned("b.mkv", "c.mkv", "rename"),
    ]
