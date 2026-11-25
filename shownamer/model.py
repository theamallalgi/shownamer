from __future__ import annotations

from typing import Protocol


class RenameArgs(Protocol):
    # INFO: shape of `argparse.Namespace` for this module.
    # INFO: used protocol instead of class because it works with `argparse.Namespace` with 0 cost @ runtime.
    dir: str
    ext: list[str]
    movie: bool
    anime: bool
    name: str | None
    format: str | None
    verbose: bool
    dry_run: bool
    title: bool
    char: str
    api_key: str | None
    tmdb_api_key: str | None
