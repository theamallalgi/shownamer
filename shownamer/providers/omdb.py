from __future__ import annotations

from pathlib import Path
from typing import Any

import requests

OMDB_KEY_FILE = Path.home() / ".shownamer_omdb_key"
OMDB_URL = "https://www.omdbapi.com/"

# INFO: one session per process keeps connections open, so the TLS handshake
# happens once per worker instead of once per request.
_session = requests.Session()

_omdb_key_cache: dict[str, bool | str | None] = {
    "checked": False,
    "key": None,
}


def get_omdb_key() -> str | None:
    if OMDB_KEY_FILE.exists():
        return OMDB_KEY_FILE.read_text().strip()

    if _omdb_key_cache["checked"]:
        return _omdb_key_cache["key"]  # type: ignore[return-value]

    print("OMDb is used as a fallback movie source when TMDb has no key or no match.")
    print("Get a free OMDb API key from https://www.omdbapi.com/apikey.aspx")
    key = input("Add OMDb key (n or empty to skip): ").strip()

    _omdb_key_cache["checked"] = True

    if not key or key.lower() == "n":
        return None

    OMDB_KEY_FILE.write_text(key)
    _omdb_key_cache["key"] = key

    return key


def get_stored_omdb_key() -> str | None:
    if OMDB_KEY_FILE.exists():
        key = OMDB_KEY_FILE.read_text().strip()
        return key or None

    return None


def _report_failure(error: Exception) -> None:
    # INFO: print the exception class only. The message of a connection error
    # holds the request URL, and the OMDb key is in the query string.
    print(f"[!] OMDb lookup failed: {type(error).__name__}")


def fetch_omdb_metadata(
    title: str,
    year: str | None = None,
    api_key: str | None = None,
) -> dict[str, Any] | None:
    params: dict[str, str | None] = {
        "t": title,
        "apikey": api_key,
        "type": "movie",
    }

    if year:
        params["y"] = year

    try:
        response = _session.get(
            OMDB_URL,
            params=params,
            timeout=8,
        )

        data = response.json()

        if data.get("Response") == "True":
            data["Source"] = "omdb"
            return data

    except (requests.exceptions.RequestException, ValueError) as e:
        _report_failure(e)

    return None


def fetch_omdb_metadata_by_imdb_id(
    imdb_id: str,
    api_key: str | None = None,
) -> dict[str, Any] | None:
    params: dict[str, str | None] = {
        "i": imdb_id,
        "apikey": api_key,
    }

    try:
        response = _session.get(
            OMDB_URL,
            params=params,
            timeout=8,
        )

        data = response.json()

        if data.get("Response") == "True":
            return data

    except (requests.exceptions.RequestException, ValueError) as e:
        _report_failure(e)

    return None
