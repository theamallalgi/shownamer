# Backwards-compatible parsing exports.

from shownamer.parsing.anime import (
    ANIME_AUDIO_TAGS,
    ANIME_OTHER_TAGS,
    ANIME_SOURCE_TAGS,
    ANIME_VIDEO_TAGS,
    extract_anime_episode,
    parse_anime_filename,
    strip_anime_release_tags,
)
from shownamer.parsing.movie import (
    COMMON_TAGS,
    clean_filename_movie,
    extract_title_and_year,
    extractTitleFallback,
)
from shownamer.parsing.show import (
    ILLEGAL_CHARS,
    clean_show_name,
    parse_filename,
    validate_format,
)

__all__ = [
    "ANIME_AUDIO_TAGS",
    "ANIME_OTHER_TAGS",
    "ANIME_SOURCE_TAGS",
    "ANIME_VIDEO_TAGS",
    "COMMON_TAGS",
    "ILLEGAL_CHARS",
    "clean_filename_movie",
    "clean_show_name",
    "extractTitleFallback",
    "extract_anime_episode",
    "extract_title_and_year",
    "parse_anime_filename",
    "parse_filename",
    "strip_anime_release_tags",
    "validate_format",
]
