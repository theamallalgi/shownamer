from __future__ import annotations

from typing import Any

from . import api, utils
from .model import RenameArgs


def resolve_movie_metadata(
    name: str,
    year: str | None,
    raw: str,
    args: RenameArgs,
) -> dict[str, Any] | None:
    # INFO: hierarchy: tmdb > omdb (both optional)
    # INFO: if omdb key is stored (not prompted here), hybrid enrichment is applyed.

    tmdb_key_raw = args.tmdb_api_key or api.get_tmdb_key()
    tmdb_key: str | None = tmdb_key_raw if isinstance(tmdb_key_raw, str) else None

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

    omdb_key_raw = args.api_key or api.get_omdb_key()

    omdb_key: str | None = omdb_key_raw if isinstance(omdb_key_raw, str) else None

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
