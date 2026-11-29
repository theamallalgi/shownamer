from __future__ import annotations

import os
import shutil

from .model import RenameArgs
from .planner import Planned


def execute_plan(
    planned: Planned,
    args: RenameArgs,
) -> tuple[str, bool]:
    """Report and apply one planned rename. Returns (path, renamed)."""
    source_path = os.path.join(args.dir, planned.source)
    target_path = os.path.join(args.dir, planned.target)

    if planned.outcome == "unchanged":
        print(f"[skip] '{planned.source}' already matches the target name.")

    elif planned.outcome == "exists":
        print(f"[skip] '{planned.target}' already exists.")

    elif planned.outcome == "collision":
        print(
            f"[skip] '{planned.source}' would also become "
            f"'{planned.target}'; '{planned.winner}' keeps it."
        )

    elif args.dry_run:
        print(f"[rename] '{planned.source}' → '{planned.target}'")

    # INFO: renames run on one thread, in sorted order. This last check only
    # guards against a file that appeared after planning, because
    # shutil.move replaces existing files on POSIX.
    elif os.path.exists(target_path):
        print(f"[skip] '{planned.target}' already exists.")

    else:
        try:
            print(f"[rename] '{planned.source}' → '{planned.target}'")
            shutil.move(source_path, target_path)
            return target_path, True

        except OSError as e:
            print(f"  → [!] Error renaming file: {e}")

    return target_path, False
