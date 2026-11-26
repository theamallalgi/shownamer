# core.py - parse files, metadata resolving renaming, titles and such
# XXX: to tweak - perf (see: titleembed.py)

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

from . import api, titleEmbed, utils
from .executor import execute_rename
from .model import MediaMode, RenameArgs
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
    if args.name:
        list_detected_media(args.dir, args.ext, args.movie, args)
        return

    filenames = scan_directory(args.dir, args.ext)

    if not args.anime:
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

    mode: MediaMode = "anime" if args.anime else "movie" if args.movie else "show"
    parsed = parse_media(raw_stem, mode)

    if parsed is None:
        if args.verbose:
            print(f"[skip] Could not parse file information from '{filename}'")

        return

    # Anime
    if args.anime:
        new_name = rename_anime(parsed, filename, args)

        if new_name:
            execute_rename(filename, new_name, args)

        return

    # Movies / TV shows
    new_name = (rename_movie if args.movie else rename_show)(parsed, args)
    if parsed is None:
        if args.verbose:
            print(f"[skip] Could not parse file information from '{filename}'")

        return

    new_name = (rename_movie if args.movie else rename_show)(parsed, args)

    new_filepath = file_path
    rename_succeeded = False

    if new_name:
        new_filepath, rename_succeeded = execute_rename(
            filename,
            new_name,
            args,
        )

    if args.title:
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
        print(f"[skip] No new name generated for '{filename}'")
