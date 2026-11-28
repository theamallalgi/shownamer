# core.py - parse files, metadata resolving renaming, titles and such
# XXX: to tweak - perf (see: titleembed.py)

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

from . import api, titleEmbed, utils
from .executor import execute_rename
from .metadata import resolve_movie_keys
from .model import RenameArgs, resolve_mode
from .parsing.adapters import parse_media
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

    # INFO: movie mode stays sequential until threading it is decided (#20).
    # Anything that needs one file at a time belongs in this condition.
    if mode == "movie":
        for filename in filenames:
            process_file(filename, args)
        return

    with ThreadPoolExecutor(max_workers=4) as executor:
        list(
            executor.map(
                partial(process_file, args=args),
                filenames,
            )
        )


def process_file(
    filename: str,
    args: RenameArgs,
) -> None:
    if args.format:
        try:
            utils.validate_format(args.format)
        except ValueError as e:
            print(f"[!] Error: {e}")
            return

    if args.verbose:
        print(f"Processing: {filename}")

    file_path = os.path.join(args.dir, filename)
    raw_stem = os.path.splitext(filename)[0]

    mode = resolve_mode(args)
    parsed = parse_media(raw_stem, mode)

    if parsed is None:
        if args.verbose:
            print(f"[skip] Cannot parse filename: '{filename}'")

        return

    if mode == "anime":
        new_name = rename_anime(parsed, filename, args)
    elif mode == "movie":
        new_name = rename_movie(parsed, args)
    else:
        new_name = rename_show(parsed, args)

    new_filepath = file_path
    rename_succeeded = False

    if new_name:
        new_filepath, rename_succeeded = execute_rename(
            filename,
            new_name,
            args,
        )

    # INFO: anime embeds a title only for resolved names. Show and movie keep
    # their existing fallback to the original filename stem.
    if args.title and (new_name or mode != "anime"):
        resolved_name = new_name if new_name else os.path.splitext(filename)[0]

        title_str = _buildTitleStr(
            resolved_name,
            args,
            parsed,
        )

        if args.dry_run:
            print(f"  → [title] Would embed: {title_str}")

        else:
            target_path = Path(new_filepath) if rename_succeeded else Path(file_path)

            success = titleEmbed.embedTitle(
                target_path,
                title_str,
            )

            if args.verbose:
                if success:
                    print(f"  → [title] Embedded: {title_str}")
                else:
                    print(
                        "  → [title] Failed to embed metadata (ffmpeg/mutagen required)"
                    )

    elif args.verbose and not new_name:
        print(f"[skip] No new name generated: '{filename}'")
