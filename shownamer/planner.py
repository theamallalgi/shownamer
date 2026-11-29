# planner.py - decide, before any file moves, what happens to each rename

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Literal

Outcome = Literal["rename", "unchanged", "exists", "collision"]


@dataclass(frozen=True, slots=True)
class Planned:
    source: str
    target: str
    outcome: Outcome
    # INFO: for a collision, the source file that keeps the target name.
    winner: str | None = None


def plan_renames(
    renames: Iterable[tuple[str, str]],
    exists: Callable[[str], bool],
) -> list[Planned]:
    """Decide every rename before any file moves.

    `renames` holds (source, target) file names. The result is sorted by
    source name, so it never depends on the input order or on which worker
    finished first. A target that already exists is always skipped, even if
    that file is itself being renamed. When several sources want one target,
    the first in sorted order keeps it.
    """
    claimed: dict[str, str] = {}
    plan: list[Planned] = []

    for source, target in sorted(renames):
        if source == target:
            plan.append(Planned(source, target, "unchanged"))
        elif exists(target):
            plan.append(Planned(source, target, "exists"))
        elif target in claimed:
            plan.append(Planned(source, target, "collision", claimed[target]))
        else:
            claimed[target] = source
            plan.append(Planned(source, target, "rename"))

    return plan
