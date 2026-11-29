from __future__ import annotations

import threading
from typing import Any

import requests

KITSU_URL = "https://kitsu.io/api/edge"

# INFO: one session per process keeps connections open, so the TCP and TLS
# handshake happens once per worker instead of once per request.
_session = requests.Session()

_anime_search_cache: dict[str, list[dict[str, Any]]] = {}
_anime_episode_cache: dict[tuple[str, int], dict[str, Any] | None] = {}

# INFO: a lock per query makes concurrent callers wait for the first search
# instead of repeating it. Failed requests are never cached, so the next call
# retries.
_search_locks: dict[str, threading.Lock] = {}
_search_locks_guard = threading.Lock()


def _search_lock_for(query: str) -> threading.Lock:
    with _search_locks_guard:
        return _search_locks.setdefault(query, threading.Lock())


def search_anime(query: str) -> list[dict[str, Any]]:
    if query in _anime_search_cache:
        return _anime_search_cache[query]

    with _search_lock_for(query):
        # INFO: a caller that waited on the lock finds the result here.
        if query in _anime_search_cache:
            return _anime_search_cache[query]

        response = _session.get(
            f"{KITSU_URL}/anime",
            params={
                "filter[text]": query,
                "page[limit]": 5,
            },
            timeout=(5, 10),
        )

        response.raise_for_status()

        results: list[dict[str, Any]] = []

        for item in response.json()["data"]:
            attributes = item["attributes"]
            start_date = attributes.get("startDate")

            results.append(
                {
                    "id": item["id"],
                    "title": attributes["canonicalTitle"],
                    "titles": attributes["titles"],
                    "type": attributes["subtype"],
                    "episodes": attributes["episodeCount"],
                    "year": start_date[:4] if start_date else None,
                }
            )

        _anime_search_cache[query] = results

        return results


def get_anime_episode(
    anime_id: str,
    episode_number: int,
) -> dict[str, Any] | None:
    cache_key = (anime_id, episode_number)

    if cache_key in _anime_episode_cache:
        return _anime_episode_cache[cache_key]

    try:
        response = _session.get(
            f"{KITSU_URL}/anime/{anime_id}/episodes",
            params={
                "filter[number]": episode_number,
                "page[limit]": 1,
            },
            timeout=(5, 10),
        )

        response.raise_for_status()

        data = response.json().get("data", [])

        if not data:
            _anime_episode_cache[cache_key] = None
            return None

        attributes = data[0].get("attributes", {})
        number = attributes.get("number")

        if number is None:
            _anime_episode_cache[cache_key] = None
            return None

        title = (
            attributes.get("canonicalTitle")
            or attributes.get("titles", {}).get("en")
            or attributes.get("titles", {}).get("en_jp")
            or f"Episode {number}"
        )

        episode = {
            "number": int(number),
            "title": title,
        }

        _anime_episode_cache[cache_key] = episode

        return episode

    except requests.exceptions.RequestException:
        return None
