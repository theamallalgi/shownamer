# core.py - parse files, metadata resolving renaming, titles and such
# XXX: to tweak - perf (see: titleembed.py)

from __future__ import annotations

import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from typing import Any

from . import api, titleEmbed, utils
from .model import RenameArgs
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


def process_directory(args: RenameArgs) -> None:
    if args.name:
        list_detected_media(args.dir, args.ext, args.movie, args)
        return

    filenames = [
        filename
        for filename in os.listdir(args.dir)
        if os.path.splitext(filename)[1][1:].lower() in [e.lower() for e in args.ext]
    ]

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

    # Anime
    if args.anime:
        new_name = rename_anime(
            raw_stem,
            filename,
            args,
        )

        if not new_name:
            return

        file_ext = os.path.splitext(filename)[1]
        new_filename = new_name + file_ext
        new_filepath = os.path.join(
            args.dir,
            new_filename,
        )

        if filename == new_filename:
            print(f"[skip] '{filename}' already matches the target name.")

        elif not args.dry_run:
            if os.path.exists(new_filepath):
                print(f"[skip] '{new_filename}' already exists.")

            else:
                try:
                    print(f"[rename] '{filename}' → '{new_filename}'")

                    shutil.move(
                        file_path,
                        new_filepath,
                    )

                except OSError as e:
                    print(f"  → [!] Error renaming file: {e}")

        else:
            print(f"[rename] '{filename}' → '{new_filename}'")

        return

    # Movies / TV shows
    file_info = utils.parse_filename(
        raw_stem,
        args.movie,
    )

    if not file_info:
        if args.verbose:
            print(f"[skip] Could not parse file information from '{filename}'")

        return

    file_info["raw"] = raw_stem

    rename_succeeded = False
    new_name = ""
    new_filepath: str = file_path

    if args.movie:
        new_name = rename_movie(
            file_info,
            args,
        )

    else:
        if not file_info.get("is_movie"):
            new_name = rename_show(
                file_info,
                args,
            )

    if new_name:
        file_ext = os.path.splitext(filename)[1]
        new_filename = new_name + file_ext
        new_filepath = os.path.join(
            args.dir,
            new_filename,
        )

        if filename == new_filename:
            print(f"[skip] '{filename}' already matches the target name.")

        elif not args.dry_run:
            if os.path.exists(new_filepath):
                print(f"[skip] '{new_filename}' already exists.")

            else:
                try:
                    print(f"[rename] '{filename}' → '{new_filename}'")

                    shutil.move(
                        file_path,
                        new_filepath,
                    )

                    rename_succeeded = True

                except OSError as e:
                    print(f"  → [!] Error renaming file: {e}")

        else:
            print(f"[rename] '{filename}' → '{new_filename}'")

    if args.title:
        resolved_name = new_name if new_name else os.path.splitext(filename)[0]

        title_str = _buildTitleStr(
            resolved_name,
            args,
            file_info,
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
