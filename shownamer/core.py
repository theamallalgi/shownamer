# core.py - parse files, metadata resolving renaming, titles and such
# XXX: to tweak - perf (see: titleembed.py)

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from . import api, titleEmbed, utils
from .executor import execute_plan
from .metadata import resolve_movie_keys
from .model import ParsedMedia, RenameArgs, resolve_mode
from .parsing.adapters import parse_media
from .planner import plan_renames
from .renamer import (
    _buildTitleStr,
    rename_anime,
    rename_movie,
    rename_show,
)
from .report import (
    format_episode_ranges,
    format_ranges,
    list_detected_media,
)
from .scan import scan_directory


@dataclass(frozen=True, slots=True)
class Resolved:
    filename: str
    parsed: ParsedMedia
    new_name: str | None


def process_directory(args: RenameArgs) -> None:
    mode = resolve_mode(args)

    if args.name:
        if mode == "movie":
            resolve_movie_keys(args)

        # INFO: --name ignores --anime and lists with the show parser (see #10).
        list_detected_media(args.dir, args.ext, mode == "movie", args)
        return

    filenames = scan_directory(args.dir, args.ext)

    # INFO: prompts happen once, here, before any file is processed.
    if mode == "movie" and filenames:
        resolve_movie_keys(args)

    # INFO: three phases on one 4-worker pool. Workers resolve names (the
    # network-heavy part). The main thread then plans every rename, so a
    # contested target goes to the first filename in sorted order whatever the
    # worker timing, and renames in that order. Title embedding (ffmpeg) runs
    # on the pool last. Anything that needs one file at a time (for example a
    # per-file prompt) must take a sequential path here.
    with ThreadPoolExecutor(max_workers=4) as pool:
        resolved = [
            item
            for item in pool.map(partial(resolve_file, args=args), filenames)
            if item is not None
        ]
        resolved.sort(key=lambda item: item.filename)

        results = rename_files(resolved, args)

        if args.title:
            embed_titles(pool, resolved, results, args)


def resolve_file(
    filename: str,
    args: RenameArgs,
) -> Resolved | None:
    if args.format:
        try:
            utils.validate_format(args.format)
        except ValueError as e:
            print(f"[!] Error: {e}")
            return None

    if args.verbose:
        print(f"Processing: {filename}")

    raw_stem = os.path.splitext(filename)[0]

    mode = resolve_mode(args)
    parsed = parse_media(raw_stem, mode)

    if parsed is None:
        if args.verbose:
            print(f"[skip] Cannot parse filename: '{filename}'")

        return None

    if mode == "anime":
        new_name = rename_anime(parsed, filename, args)
    elif mode == "movie":
        new_name = rename_movie(parsed, args)
    else:
        new_name = rename_show(parsed, args)

    # INFO: anime embeds a title only for resolved names. Show and movie keep
    # their existing fallback to the original filename stem, so no skip
    # message is printed for them when --title is set.
    if args.verbose and not new_name and not (args.title and mode != "anime"):
        print(f"[skip] No new name generated: '{filename}'")

    return Resolved(filename, parsed, new_name or None)


def rename_files(
    resolved: list[Resolved],
    args: RenameArgs,
) -> dict[str, tuple[str, bool]]:
    renames = [
        (item.filename, item.new_name + os.path.splitext(item.filename)[1])
        for item in resolved
        if item.new_name
    ]

    plan = plan_renames(
        renames,
        lambda name: os.path.exists(os.path.join(args.dir, name)),
    )

    # INFO: the plan is sorted by source name, so this runs in that order.
    return {planned.source: execute_plan(planned, args) for planned in plan}


def embed_titles(
    pool: ThreadPoolExecutor,
    resolved: list[Resolved],
    results: dict[str, tuple[str, bool]],
    args: RenameArgs,
) -> None:
    mode = resolve_mode(args)
    jobs: list[tuple[Path, str]] = []

    for item in resolved:
        if not item.new_name and mode == "anime":
            continue

        resolved_name = item.new_name or os.path.splitext(item.filename)[0]

        title_str = _buildTitleStr(
            resolved_name,
            args,
            item.parsed,
        )

        if args.dry_run:
            print(f"  → [title] Would embed: {title_str}")
            continue

        path, renamed = results.get(item.filename, ("", False))
        target = Path(path) if renamed else Path(args.dir, item.filename)

        jobs.append((target, title_str))

    outcomes = pool.map(lambda job: titleEmbed.embedTitle(*job), jobs)

    for (_, title_str), success in zip(jobs, outcomes, strict=True):
        if not args.verbose:
            continue

        if success:
            print(f"  → [title] Embedded: {title_str}")
        else:
            print("  → [title] Failed to embed metadata (ffmpeg/mutagen required)")
