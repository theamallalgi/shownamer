from __future__ import annotations

import os
import re
import textwrap
from typing import Any

from . import api, utils
from .metadata import resolve_movie_metadata
from .model import RenameArgs


def get_rating(media_info: dict[str, Any], source: str) -> str:
    for rating in media_info.get("Ratings", []):
        if rating.get("Source") == source:
            return rating.get("Value", "N/A")

    return "N/A"


def _print_field(label: str, value: Any) -> None:
    if value and value != "N/A":
        print(f"{label}: {value}")


def format_episode_ranges(episodes: list[int]) -> str:
    episodes = sorted(episodes)

    if not episodes:
        return ""

    ranges: list[tuple[int, int]] = []

    start: int = episodes[0]
    end: int = episodes[0]

    for ep in episodes[1:]:
        if ep == end + 1:
            end = ep
        else:
            ranges.append((start, end))
            start = end = ep

    ranges.append((start, end))

    parts: list[str] = [str(s) if s == e else f"{s}-{e}" for s, e in ranges]

    return ", ".join(parts)


def format_ranges(numbers: list[int]) -> str:
    numbers = sorted(numbers)

    if not numbers:
        return "None"

    ranges: list[tuple[int, int]] = []

    start: int = numbers[0]
    end: int = numbers[0]

    for n in numbers[1:]:
        if n == end + 1:
            end = n
        else:
            ranges.append((start, end))
            start = end = n

    ranges.append((start, end))

    parts: list[str] = [f"{s:02d}" if s == e else f"{s:02d}-{e:02d}" for s, e in ranges]

    return ", ".join(parts)


def list_detected_media(
    directory: str,
    extensions: list[str],
    is_movie: bool = False,
    args: RenameArgs | None = None,
) -> None:
    if is_movie and args is None:
        raise ValueError("args is required when is_movie=True")

    media: dict[str, dict[str, Any]] = {}

    for filename in os.listdir(directory):
        file_ext = os.path.splitext(filename)[1][1:]

        if file_ext.lower() not in [e.lower() for e in extensions]:
            continue

        raw_stem = os.path.splitext(filename)[0]
        info = utils.parse_filename(
            raw_stem,
            is_movie,
        )

        if not info:
            continue

        name = str(info["name"])

        if is_movie:
            if name not in media:
                assert args is not None

                year_raw = info.get("year")
                year = str(year_raw) if year_raw is not None else None

                media_info = resolve_movie_metadata(
                    name,
                    year,
                    raw_stem,
                    args,
                )

                if media_info:
                    media[name] = {
                        "filename": filename,
                        "title": media_info.get("Title", "N/A"),
                        "year": media_info.get("Year", "N/A"),
                        "tagline": media_info.get("Tagline", "N/A"),
                        "collection": media_info.get("Collection", "N/A"),
                        "director": media_info.get("Director", "N/A"),
                        "genre": media_info.get("Genre", "N/A"),
                        "runtime": media_info.get("Runtime", "N/A"),
                        "rated": media_info.get("Rated", "N/A"),
                        "released": media_info.get("Released", "N/A"),
                        "writer": media_info.get("Writer", "N/A"),
                        "actors": media_info.get("Actors", "N/A"),
                        "plot": media_info.get("Plot", "N/A"),
                        "language": media_info.get("Language", "N/A"),
                        "country": media_info.get("Country", "N/A"),
                        "awards": media_info.get("Awards", "N/A"),
                        "imdb_rating": media_info.get("imdbRating", "N/A"),
                        "rotten_tomatoes": get_rating(
                            media_info,
                            "Rotten Tomatoes",
                        ),
                        "metacritic": get_rating(
                            media_info,
                            "Metacritic",
                        ),
                        "box_office": media_info.get("BoxOffice", "N/A"),
                        "production": media_info.get("Production", "N/A"),
                    }

        else:
            if name not in media:
                show_info = api.search_media(
                    name,
                    "shows",
                )

                all_episodes: list[dict[str, Any]] = []
                cast: list[dict[str, Any]] = []

                if show_info:
                    all_episodes = api.get_show_episodes(show_info["id"])
                    cast = api.get_show_cast(show_info["id"])

                media[name] = {
                    "show_info": show_info,
                    "all_episodes": all_episodes,
                    "cast": cast,
                    "seasons": {},
                }

            season = info["season"]
            episode = info["episode"]

            if season not in media[name]["seasons"]:
                media[name]["seasons"][season] = set()

            media[name]["seasons"][season].add(episode)

    for name, data in media.items():
        if is_movie:
            print(f"Movie Name: {data['title']}")
            print(f"Filename: {data['filename']}")

            _print_field("Year", data["year"])
            _print_field("Tagline", data["tagline"])
            _print_field("Director(s)", data["director"])
            _print_field("Genre(s)", data["genre"])
            _print_field("Runtime", data["runtime"])
            _print_field("Rated", data["rated"])
            _print_field("Released", data["released"])
            _print_field("Writer(s)", data["writer"])
            _print_field("Main Cast", data["actors"])

            wrapped_plot = textwrap.fill(
                data["plot"],
                width=80,
                subsequent_indent="      ",
            )

            print(f"Plot: {wrapped_plot}")

            _print_field("Language(s)", data["language"])
            _print_field("Country", data["country"])
            _print_field("Collection", data["collection"])
            _print_field("Awards", data["awards"])
            _print_field("IMDb Rating", data["imdb_rating"])
            _print_field("Rotten Tomatoes", data["rotten_tomatoes"])
            _print_field("Metacritic", data["metacritic"])
            _print_field("Box Office", data["box_office"])
            _print_field("Production/Studio", data["production"])

            print("---\n")

        else:
            show = data.get("show_info")

            if not show:
                print(f"[i] {name}")
                continue

            print(f"Show Name: {show.get('name', 'N/A')}")

            premiered = show.get("premiered")

            if premiered:
                print(f"Premiered: {premiered[:4]}")

            ended = show.get("ended")

            if ended:
                print(f"Ended: {ended[:4]}")

            print(f"Status: {show.get('status', 'N/A')}")
            print(f"Genres: {', '.join(show.get('genres', [])) or 'N/A'}")
            print(f"Language: {show.get('language', 'N/A')}")

            network = show.get("network")
            country = None

            if network:
                country = network.get("country", {}).get("name")

            if country:
                print(f"Country: {country}")

            runtime = show.get("runtime")

            if runtime:
                print(f"Runtime: {runtime} min")

            cast_names = [actor["person"]["name"] for actor in data.get("cast", [])[:5]]

            if cast_names:
                print(f"Main Cast: {', '.join(cast_names)}")

            rating = show.get("rating", {})

            if rating.get("average"):
                print(f"Rating: {rating['average']}")

            summary = show.get("summary")

            if summary:
                summary = re.sub(r"<[^>]*>", "", summary)

                wrapped_summary = textwrap.fill(
                    summary,
                    width=80,
                    subsequent_indent="         ",
                )

                print(f"Summary: {wrapped_summary}")

            official: dict[int, set[int]] = {}

            for ep in data["all_episodes"]:
                season = ep["season"]

                if season not in official:
                    official[season] = set()

                official[season].add(ep["number"])

            print(f"Total Seasons: {len(official)}")

            total_episode_count = sum(len(eps) for eps in official.values())

            print(f"Total Episodes: {total_episode_count}")

            print("\t")
            print("Local Collection Status:")

            present_seasons = set(data["seasons"].keys())
            official_seasons = set(official.keys())

            for season_num in sorted(present_seasons):
                owned = data["seasons"][season_num]
                total = official.get(season_num, set())

                owned_count = len(owned)
                total_count = len(total)

                if total_count and owned_count == total_count:
                    print(
                        f"[✓] Season {season_num:02}: "
                        f"{owned_count} / {total_count} "
                        "(Complete)"
                    )

                else:
                    print(
                        f"[!] Season {season_num:02}: "
                        f"{owned_count} / {total_count} "
                        "episodes"
                    )

                    if total:
                        missing = sorted(total - owned)

                        if missing:
                            available = sorted(owned)

                            print(
                                "    Available: "
                                f"Episodes "
                                f"{format_episode_ranges(available)}"
                            )

                            print(
                                "    Missing: "
                                f"Episodes "
                                f"{format_episode_ranges(missing)}"
                            )

            missing_seasons = sorted(official_seasons - present_seasons)

            print()

            if missing_seasons:
                print(f"Missing Seasons: {format_ranges(missing_seasons)}")
            else:
                print("Missing Seasons: None")

            present_episode_count = sum(
                len(season) for season in data["seasons"].values()
            )

            print()
            print("Collection Summary:")
            print(f"Seasons Present: {len(present_seasons)} / {len(official_seasons)}")
            print(f"Episodes Present: {present_episode_count} / {total_episode_count}")

            if present_episode_count == total_episode_count and len(
                present_seasons
            ) == len(official_seasons):
                print("Collection Complete")

            print("---\n")
