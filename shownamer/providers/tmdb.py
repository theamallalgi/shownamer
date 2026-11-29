from __future__ import annotations

from pathlib import Path
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

TMDB_KEY_FILE = Path.home() / ".shownamer_tmdb_key"
TMDB_URL = "https://api.themoviedb.org/3"

# INFO: retry only HTTP 429, up to 3 times, sleeping 0, 1 and 2 seconds (or the
# Retry-After header, capped at 10 s). TMDb's limit window is per second, so
# the waits stay short. Connection errors and timeouts are not retried. When
# retries run out, the last 429 is returned and _http_failed reports it.
RETRY = Retry(
    total=3,
    connect=0,
    read=0,
    status=3,
    status_forcelist=(429,),
    backoff_factor=0.5,
    retry_after_max=10,
    raise_on_status=False,
)

# INFO: one session per process keeps connections open, so the TCP and TLS
# handshake happens once per worker instead of once per request.
_session = requests.Session()
_session.mount("https://", HTTPAdapter(max_retries=RETRY))

_tmdb_key_cache: dict[str, bool | str | None] = {
    "checked": False,
    "key": None,
}


def get_tmdb_key() -> str | None:
    if TMDB_KEY_FILE.exists():
        return TMDB_KEY_FILE.read_text().strip()

    if _tmdb_key_cache["checked"]:
        return _tmdb_key_cache["key"]  # type: ignore[return-value]

    print("TMDb pulls richer movie metadata (tagline, studio, cast) than OMDb.")
    print(
        "Get a free TMDb API key (v3 auth) from https://www.themoviedb.org/settings/api"
    )
    key = input("Add TMDb key (n or empty to skip): ").strip()

    _tmdb_key_cache["checked"] = True

    if not key or key.lower() == "n":
        return None

    TMDB_KEY_FILE.write_text(key)
    _tmdb_key_cache["key"] = key

    return key


def get_stored_tmdb_key() -> str | None:
    if TMDB_KEY_FILE.exists():
        key = TMDB_KEY_FILE.read_text().strip()
        return key or None

    return None


def _tmdb_names(items: list[dict[str, Any]]) -> str:
    return ", ".join(item.get("name", "") for item in items if item.get("name"))


def _tmdb_certification(
    release_dates: dict[str, Any] | None,
    country: str = "US",
) -> str | None:
    if not release_dates:
        return None

    results = release_dates.get("results", [])

    for entry in results:
        if entry.get("iso_3166_1") == country:
            for release_date in entry.get("release_dates", []):
                certification = release_date.get("certification")

                if certification:
                    return certification

    for entry in results:
        for release_date in entry.get("release_dates", []):
            certification = release_date.get("certification")

            if certification:
                return certification

    return None


def _format_currency(amount: int | None) -> str | None:
    if not amount:
        return None

    return f"${amount:,}"


def _http_failed(response: requests.Response) -> bool:
    # INFO: an error status used to parse as an empty result and read as "no
    # match". The message leaves out the URL, which carries the api_key.
    if response.status_code < 400:
        return False

    print(f"[!] TMDb request failed: HTTP {response.status_code}")

    return True


def fetch_tmdb_metadata(
    title: str,
    year: str | None = None,
    api_key: str | None = None,
    omdb_api_key: str | None = None,
) -> dict[str, Any] | None:
    search_params: dict[str, str | None] = {
        "query": title,
        "api_key": api_key,
    }

    if year:
        search_params["year"] = year

    try:
        response = _session.get(
            f"{TMDB_URL}/search/movie",
            params=search_params,
            timeout=8,
        )

        if _http_failed(response):
            return None

        results: list[dict[str, Any]] = response.json().get("results") or []

        if not results:
            return None

        movie_id = results[0]["id"]

        details_response = _session.get(
            f"{TMDB_URL}/movie/{movie_id}",
            params={
                "api_key": api_key,
                "append_to_response": ("credits,release_dates,external_ids"),
            },
            timeout=8,
        )

        if _http_failed(details_response):
            return None

        details = details_response.json()

        if not details.get("id"):
            return None

    except (requests.exceptions.RequestException, ValueError, KeyError):
        return None

    credits = details.get("credits", {})
    crew = credits.get("crew", [])
    cast = credits.get("cast", [])

    director = next(
        (person["name"] for person in crew if person.get("job") == "Director"),
        "N/A",
    )

    writer = next(
        (
            person["name"]
            for person in crew
            if person.get("job") in ("Writer", "Screenplay")
        ),
        "N/A",
    )

    actors = ", ".join(person["name"] for person in cast[:3]) or "N/A"

    release_date = details.get("release_date") or ""
    collection = details.get("belongs_to_collection")

    external_ids: dict[str, Any] = details.get("external_ids") or {}
    imdb_id = external_ids.get("imdb_id")

    metadata: dict[str, Any] = {
        "Source": "tmdb",
        "Title": details.get("title") or title,
        "Year": release_date[:4] if release_date else "N/A",
        "Tagline": details.get("tagline") or "N/A",
        "Director": director,
        "Genre": (_tmdb_names(details.get("genres", [])) or "N/A"),
        "Runtime": (f"{details['runtime']} min" if details.get("runtime") else "N/A"),
        "Rated": (_tmdb_certification(details.get("release_dates")) or "N/A"),
        "Released": release_date or "N/A",
        "Writer": writer,
        "Actors": actors,
        "Plot": details.get("overview") or "N/A",
        "Language": details.get(
            "original_language",
            "N/A",
        ),
        "Country": (_tmdb_names(details.get("production_countries", [])) or "N/A"),
        "Awards": "N/A",
        "imdbRating": str(details.get("vote_average", "N/A")),
        "Ratings": [],
        "BoxOffice": (_format_currency(details.get("revenue")) or "N/A"),
        "Production": (_tmdb_names(details.get("production_companies", [])) or "N/A"),
        "Collection": (collection.get("name") if collection else "N/A"),
    }

    if imdb_id and omdb_api_key:
        from .. import api

        enrichment = api.fetch_omdb_metadata_by_imdb_id(
            imdb_id,
            omdb_api_key,
        )

        if enrichment:
            metadata["Ratings"] = enrichment.get(
                "Ratings",
                [],
            )

            metadata["Awards"] = enrichment.get(
                "Awards",
                "N/A",
            )

            if metadata["BoxOffice"] == "N/A":
                metadata["BoxOffice"] = enrichment.get(
                    "BoxOffice",
                    "N/A",
                )

            if metadata["Rated"] == "N/A":
                metadata["Rated"] = enrichment.get(
                    "Rated",
                    "N/A",
                )

    return metadata
