from __future__ import annotations

import threading
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

BASE_URL = "https://api.tvmaze.com"

# INFO: (connect, read) seconds, same as Kitsu.
TIMEOUT = (5, 10)

# INFO: retry only HTTP 429, up to 3 times, sleeping 0, 4 and 8 seconds (or
# the Retry-After header, capped at 10 s, the length of TVMaze's rate-limit
# window). Connection errors and timeouts are not retried. When retries run
# out, the last 429 response is returned so raise_for_status reports it.
RETRY = Retry(
    total=3,
    connect=0,
    read=0,
    status=3,
    status_forcelist=(429,),
    backoff_factor=2,
    retry_after_max=10,
    raise_on_status=False,
)

# INFO: one session per process reuses connections across requests.
_session = requests.Session()
_session.mount("http://", HTTPAdapter(max_retries=RETRY))
_session.mount("https://", HTTPAdapter(max_retries=RETRY))

# INFO: results are cached for the whole run. A lock per key makes concurrent
# callers wait for the first request instead of repeating it. Failed requests
# are never cached, so the next call retries.
_search_cache: dict[tuple[str, str], dict[str, Any] | None] = {}
_episode_cache: dict[str, dict[tuple[int, int], dict[str, Any]]] = {}
_locks: dict[tuple[str, ...], threading.Lock] = {}
_locks_guard = threading.Lock()


def _lock_for(*key: str) -> threading.Lock:
    with _locks_guard:
        return _locks.setdefault(key, threading.Lock())


def search_media(
    name: str,
    media_type: str = "shows",
) -> dict[str, Any] | None:
    endpoint = f"search/{media_type}"
    key = (media_type, name.casefold().strip())

    if key in _search_cache:
        return _search_cache[key]

    with _lock_for("search", *key):
        # INFO: a caller that waited on the lock finds the result here.
        if key in _search_cache:
            return _search_cache[key]

        try:
            response = _session.get(
                f"{BASE_URL}/{endpoint}",
                params={"q": name},
                timeout=TIMEOUT,
            )

            response.raise_for_status()

            results = response.json()

        except requests.exceptions.RequestException as e:
            print(f"[!] Error searching for {name}: {e}")
            return None

        show = results[0]["show"] if results else None

        _search_cache[key] = show

        return show


def _episode_index(
    show_id: str,
) -> dict[tuple[int, int], dict[str, Any]]:
    key = str(show_id)

    cached = _episode_cache.get(key)

    if cached is not None:
        return cached

    with _lock_for("episodes", key):
        cached = _episode_cache.get(key)

        if cached is not None:
            return cached

        episodes = get_show_episodes(key)

        # INFO: get_show_episodes returns [] on failure, so an empty list is
        # not cached.
        if not episodes:
            return {}

        index: dict[tuple[int, int], dict[str, Any]] = {}

        for episode in episodes:
            number = episode.get("number")

            if number is not None:
                index.setdefault((episode["season"], number), episode)

        _episode_cache[key] = index

        return index


def get_episode_by_number(
    show_id: str,
    season: int,
    episode: int,
) -> dict[str, Any] | None:
    return _episode_index(show_id).get((season, episode))


def get_show_episodes(
    show_id: str,
) -> list[dict[str, Any]]:
    try:
        response = _session.get(
            f"{BASE_URL}/shows/{show_id}/episodes",
            timeout=TIMEOUT,
        )

        response.raise_for_status()

        return response.json()

    except requests.exceptions.RequestException as e:
        print(f"[!] Error getting episode list for show {show_id}: {e}")

    return []


def get_show_cast(
    show_id: str,
) -> list[dict[str, Any]]:
    try:
        response = _session.get(
            f"{BASE_URL}/shows/{show_id}/cast",
            timeout=TIMEOUT,
        )

        response.raise_for_status()

        return response.json()

    except requests.exceptions.RequestException as e:
        print(f"[!] Error getting cast for show {show_id}: {e}")

    return []
