from __future__ import annotations

import os
import shutil
import threading

from .model import RenameArgs

# INFO: makes the exists() check and the move one step. Without it, workers
# racing for the same target can both pass the check, and shutil.move then
# replaces the first file on POSIX.
_rename_lock = threading.Lock()


def execute_rename(
    filename: str,
    new_name: str,
    args: RenameArgs,
) -> tuple[str, bool]:
    file_path = os.path.join(args.dir, filename)

    if not new_name:
        return file_path, False

    file_ext = os.path.splitext(filename)[1]
    new_filename = new_name + file_ext
    new_filepath = os.path.join(args.dir, new_filename)

    if filename == new_filename:
        print(f"[skip] '{filename}' already matches the target name.")

    elif not args.dry_run:
        with _rename_lock:
            if os.path.exists(new_filepath):
                print(f"[skip] '{new_filename}' already exists.")

            else:
                try:
                    print(f"[rename] '{filename}' → '{new_filename}'")
                    shutil.move(file_path, new_filepath)
                    return new_filepath, True

                except OSError as e:
                    print(f"  → [!] Error renaming file: {e}")

    else:
        print(f"[rename] '{filename}' → '{new_filename}'")

    return new_filepath, False
