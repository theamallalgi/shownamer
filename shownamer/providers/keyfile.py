# keyfile.py - read and write API key files that only the owner can access

from __future__ import annotations

import contextlib
import os
from dataclasses import dataclass
from pathlib import Path

PRIVATE_MODE = 0o600
_GROUP_OTHER_BITS = 0o077
_POSIX = os.name == "posix"


@dataclass(slots=True)
class KeyCache:
    """Remembers that the key prompt already ran, and the key it returned."""

    checked: bool = False
    key: str | None = None


def read_key(path: Path) -> str | None:
    """Return the stripped key text, or None when the file does not exist.

    An existing file that group or others can access is tightened to 0600.
    """
    try:
        fd = os.open(path, os.O_RDONLY)
    except FileNotFoundError:
        return None

    with os.fdopen(fd) as file:
        # INFO: fstat on the open descriptor replaces a separate exists()
        # stat, so the check costs no extra system call.
        if _POSIX and os.fstat(fd).st_mode & _GROUP_OTHER_BITS:
            with contextlib.suppress(OSError):
                os.fchmod(fd, PRIVATE_MODE)

        return file.read().strip()


def write_key(path: Path, key: str) -> None:
    """Write the key to a file that only the owner can read or write."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, PRIVATE_MODE)

    with os.fdopen(fd, "w") as file:
        if _POSIX:
            os.fchmod(fd, PRIVATE_MODE)

        file.write(key)
