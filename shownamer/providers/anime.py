from __future__ import annotations

from typing import Any

from .kitsu import get_anime_episode, search_anime

_anime_cache: dict[str, dict[str, Any] | None] = {}


def find_best_anime(query: str) -> dict[str, Any] | None:
    cache_key = query.casefold().strip()

    if cache_key in _anime_cache:
        return _anime_cache[cache_key]

    results = search_anime(query)

    query = query.casefold().strip()

    best = None
    best_score = -1

    for anime in results:
        if anime["type"].lower() != "tv":
            continue

        titles = anime["titles"]

        candidates = {
            anime["title"],
            titles.get("en"),
            titles.get("en_jp"),
            titles.get("en_us"),
        }

        candidates = {title.casefold().strip() for title in candidates if title}

        if query in candidates:
            score = 1000
        elif any(query in title or title in query for title in candidates):
            score = 600
        else:
            score = 0

        if score > best_score:
            best = anime
            best_score = score

    _anime_cache[cache_key] = best

    return best


def get_anime_metadata(title: str, episode: int) -> dict[str, Any] | None:
    anime = find_best_anime(title)

    if not anime:
        return None

    episode_info = get_anime_episode(
        anime["id"],
        episode,
    )

    if not episode_info:
        return None

    return {
        "title": anime["title"],
        "year": anime["year"],
        "episode": episode_info["number"],
        "episode_title": episode_info["title"],
    }
