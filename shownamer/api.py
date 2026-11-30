# api.py - api stuff mostly (tvmaze, omdb, tmdb, kitsu)
#
# INFO: re-exports the provider functions and public constants. Callers use
# api.<name>; private provider names stay in their own module.

from __future__ import annotations

from .providers.kitsu import (
    KITSU_URL,
    get_anime_episode,
    search_anime,
)
from .providers.omdb import (
    OMDB_KEY_FILE,
    OMDB_URL,
    fetch_omdb_metadata,
    fetch_omdb_metadata_by_imdb_id,
    get_omdb_key,
    get_stored_omdb_key,
)
from .providers.tmdb import (
    TMDB_KEY_FILE,
    TMDB_URL,
    fetch_tmdb_metadata,
    get_stored_tmdb_key,
    get_tmdb_key,
)
from .providers.tvmaze import (
    BASE_URL,
    get_episode_by_number,
    get_show_cast,
    get_show_episodes,
    search_media,
)

__all__ = [
    "BASE_URL",
    "KITSU_URL",
    "OMDB_KEY_FILE",
    "OMDB_URL",
    "TMDB_KEY_FILE",
    "TMDB_URL",
    "fetch_omdb_metadata",
    "fetch_omdb_metadata_by_imdb_id",
    "fetch_tmdb_metadata",
    "get_anime_episode",
    "get_episode_by_number",
    "get_omdb_key",
    "get_show_cast",
    "get_show_episodes",
    "get_stored_omdb_key",
    "get_stored_tmdb_key",
    "get_tmdb_key",
    "search_anime",
    "search_media",
]
