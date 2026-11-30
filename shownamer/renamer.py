from __future__ import annotations

import re

from . import api, titleEmbed, utils
from .metadata import resolve_movie_metadata
from .model import ParsedMedia, RenameArgs
from .providers.anime import get_anime_metadata


def build_title_str(
    resolvedName: str,
    args: RenameArgs,
    parsed: ParsedMedia,
) -> str:
    if args.format:
        return resolvedName

    if parsed.mode == "movie":
        name, _, year = resolvedName.rpartition(" (")

        return titleEmbed.buildMovieTitle(
            name,
            year.rstrip(")"),
        )

    if parsed.mode == "anime":
        # INFO: only reached for resolved names (see embed_titles), so the
        # episode is set. The default anime name is "<title> - <NN>. <episode title>".
        assert parsed.episode is not None

        match = re.search(r" - \d+\. (.+)$", resolvedName)
        title = match.group(1) if match else resolvedName

        # INFO: the anime parser discards the season (A6), so it defaults to 1.
        return titleEmbed.buildShowTitle(
            parsed.name,
            1,
            parsed.episode,
            title,
        )

    # INFO: show parsing always sets season and episode.
    assert parsed.season is not None
    assert parsed.episode is not None

    title = resolvedName.split(" - ", 1)[-1] if " - " in resolvedName else resolvedName

    return titleEmbed.buildShowTitle(
        parsed.name,
        parsed.season,
        parsed.episode,
        title,
    )


def rename_show(
    parsed: ParsedMedia,
    args: RenameArgs,
) -> str | None:
    # INFO: show parsing always sets season and episode.
    assert parsed.season is not None
    assert parsed.episode is not None

    media_info = api.search_media(
        parsed.name,
        "shows",
    )

    if not media_info:
        if args.verbose:
            print(f"[skip] Show not found: '{parsed.name}'")

        return None

    show_id = media_info["id"]

    episode_info = api.get_episode_by_number(
        show_id,
        parsed.season,
        parsed.episode,
    )

    if not episode_info:
        if args.verbose:
            print(
                f"[skip] Episode not found: "
                f"S{parsed.season:02}"
                f"E{parsed.episode:02} "
                f"of '{media_info['name']}'"
            )

        return None

    format_str = args.format or "{name} S{season:02}E{episode:02} - {title}"

    try:
        return format_str.format(
            name=utils.clean_show_name(
                media_info["name"],
                args.char,
            ),
            season=parsed.season,
            episode=parsed.episode,
            title=utils.clean_show_name(
                episode_info["name"],
                args.char,
            ),
            year=(
                media_info.get(
                    "premiered",
                    "N/A",
                ).split("-")[0]
                if media_info.get("premiered")
                else "N/A"
            ),
        )

    except KeyError as e:
        print(f"[!] Unknown placeholder in --format: {e}")
        return None


def rename_movie(
    parsed: ParsedMedia,
    args: RenameArgs,
) -> str | None:
    media_info = resolve_movie_metadata(
        parsed.name,
        parsed.year,
        parsed.raw_stem,
        args,
    )

    if not media_info:
        if args.verbose:
            print(f"[skip] Movie not found: '{parsed.name}'")

        return None

    format_str = args.format or "{name} ({year})"

    try:
        return format_str.format(
            name=utils.clean_show_name(
                media_info["Title"],
                args.char,
            ),
            year=media_info.get(
                "Year",
                "N/A",
            ),
            director=media_info.get(
                "Director",
                "N/A",
            ).split(",")[0],
            genre=media_info.get(
                "Genre",
                "N/A",
            ).split(",")[0],
        )

    except KeyError as e:
        print(f"[!] Unknown placeholder in --format: {e}")
        return None


def rename_anime(
    parsed: ParsedMedia,
    filename: str,
    args: RenameArgs,
) -> str | None:
    if parsed.episode is None:
        if args.verbose:
            print(f"[skip] Episode not detected: '{filename}'")

        return None

    anime_info = get_anime_metadata(parsed.name, parsed.episode)

    if not anime_info:
        if args.verbose:
            print(f"[skip] Anime metadata not found: '{filename}'")

        return None

    format_str = args.format or "{title} - {episode:02}. {episode_title}"

    series = utils.clean_show_name(
        anime_info["title"],
        args.char,
    )

    try:
        return format_str.format(
            name=series,
            title=series,
            # INFO: the anime parser discards the season (A6), so it defaults to 1.
            season=1,
            episode=anime_info["episode"],
            episode_title=utils.clean_show_name(
                anime_info["episode_title"],
                args.char,
            ),
            year=anime_info.get("year") or "N/A",
        )

    except KeyError as e:
        print(f"[!] Unknown placeholder in --format: {e}")
        return None
