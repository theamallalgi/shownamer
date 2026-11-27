from __future__ import annotations

from typing import Any

from . import api, utils
from .model import RenameArgs


def resolve_movie_keys(args: RenameArgs) -> None:
    # INFO: resolves the movie API keys once, before any file is processed, and
    # INFO: writes the effective keys back onto args. A key given on the command
    # INFO: line disables prompting; stored key files are still used silently.
    prompt = not (args.tmdb_api_key or args.api_key)

    if not args.tmdb_api_key:
        args.tmdb_api_key = api.get_tmdb_key() if prompt else api.get_stored_tmdb_key()

    if not args.api_key:
        args.api_key = api.get_omdb_key() if prompt else api.get_stored_omdb_key()


def resolve_movie_metadata(
    name: str,
    year: str | None,
    raw: str,
    args: RenameArgs,
) -> dict[str, Any] | None:
    # INFO: hierarchy: tmdb > omdb (both optional)
    # INFO: if omdb key is stored (not prompted here), hybrid enrichment is applyed.

    tmdb_key = args.tmdb_api_key

    omdb_hint_key = api.get_stored_omdb_key()

    if tmdb_key:
        media_info = api.fetch_tmdb_metadata(
            name,
            year,
            tmdb_key,
            omdb_hint_key,
        )

        if not media_info:
            fallback_title, fallback_year = utils.extractTitleFallback(raw)

            if fallback_title:
                if args.verbose:
                    print(
                        "  → [fallback] Retrying TMDb with "
                        f"extracted title: '{fallback_title}'"
                    )

                media_info = api.fetch_tmdb_metadata(
                    fallback_title,
                    fallback_year,
                    tmdb_key,
                    omdb_hint_key,
                )

        if media_info:
            if args.verbose:
                print(f"  → [TMDb] Match found: '{media_info.get('Title', name)}'")

            return media_info

        if args.verbose:
            print(f"  → [TMDb] No match for '{name}', falling back to OMDb")

    elif args.verbose:
        print("  → [TMDb] Skipped (no key configured)")

    omdb_key = args.api_key

    if not omdb_key:
        if args.verbose:
            print("  → [OMDb] Skipped (no key configured)")

        return None

    media_info = api.fetch_omdb_metadata(
        name,
        year,
        omdb_key,
    )

    if not media_info:
        fallback_title, fallback_year = utils.extractTitleFallback(raw)

        if fallback_title:
            if args.verbose:
                print(
                    "  → [fallback] Retrying OMDb with "
                    f"extracted title: '{fallback_title}'"
                )

            media_info = api.fetch_omdb_metadata(
                fallback_title,
                fallback_year,
                omdb_key,
            )

    if media_info and args.verbose:
        print(f"  → [OMDb] Match found: '{media_info.get('Title', name)}'")

    return media_info
