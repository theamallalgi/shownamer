from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

MediaMode = Literal["show", "movie", "anime"]


@dataclass(frozen=True, slots=True)
class ParsedMedia:
    mode: MediaMode
    name: str
    raw_stem: str
    year: str | None = None
    season: int | None = None
    episode: int | None = None
    episode_title: str | None = None


class RenameArgs(Protocol):
    # INFO: shape of `argparse.Namespace` for this module.
    # INFO: used protocol instead of class because it works with
    # INFO: `argparse.Namespace` with 0 cost @ runtime.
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


def resolve_mode(args: RenameArgs) -> MediaMode:
    # INFO: --movie and --anime are mutually exclusive (rejected in __main__.py).
    if args.anime:
        return "anime"

    if args.movie:
        return "movie"

    return "show"
