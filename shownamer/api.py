# api.py - api stuff mostly (tvmaze, omdb, tmdb, kitsu)

from __future__ import annotations

import requests

from .providers.kitsu import (
    KITSU_URL,
    _anime_episode_cache,
    _anime_search_cache,
    get_anime_episode,
    search_anime,
)
from .providers.omdb import (
    OMDB_KEY_FILE,
    OMDB_URL,
    _omdb_key_cache,
    fetch_omdb_metadata,
    fetch_omdb_metadata_by_imdb_id,
    get_omdb_key,
    get_stored_omdb_key,
)
from .providers.tmdb import (
    TMDB_KEY_FILE,
    TMDB_URL,
    _format_currency,
    _tmdb_certification,
    _tmdb_key_cache,
    _tmdb_names,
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
