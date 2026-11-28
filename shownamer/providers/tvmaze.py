from __future__ import annotations

from typing import Any

import requests

BASE_URL = "http://api.tvmaze.com"

# INFO: (connect, read) seconds, same as Kitsu.
TIMEOUT = (5, 10)

# INFO: one session per process reuses connections across requests.
_session = requests.Session()


def search_media(
    name: str,
    media_type: str = "shows",
) -> dict[str, Any] | None:
    endpoint = f"search/{media_type}"

    try:
        response = _session.get(
            f"{BASE_URL}/{endpoint}",
            params={"q": name},
            timeout=TIMEOUT,
        )

        response.raise_for_status()

        results = response.json()

        if results:
            return results[0]["show"]

    except requests.exceptions.RequestException as e:
        print(f"[!] Error searching for {name}: {e}")

    return None


def get_episode_by_number(
    show_id: str,
    season: int,
    episode: int,
) -> dict[str, Any] | None:
    try:
        response = _session.get(
            f"{BASE_URL}/shows/{show_id}/episodebynumber",
            params={
                "season": season,
                "number": episode,
            },
            timeout=TIMEOUT,
        )

        response.raise_for_status()

        return response.json()

    except requests.exceptions.RequestException as e:
        print(f"[!] Error getting episode S{season:02}E{episode:02}: {e}")

    return None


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
