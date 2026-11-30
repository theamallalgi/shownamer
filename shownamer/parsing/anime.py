from __future__ import annotations

import re
from typing import TypedDict

ANIME_VIDEO_TAGS = [
    "480p",
    "576p",
    "720p",
    "1080p",
    "1440p",
    "2160p",
    "4k",
    "8k",
    "x264",
    "x265",
    "h264",
    "h265",
    "hevc",
    "av1",
]

ANIME_SOURCE_TAGS = [
    "bluray",
    "brrip",
    "webrip",
    "web-dl",
    "webdl",
    "hdtv",
    "dvdrip",
    "dvd",
]

ANIME_AUDIO_TAGS = [
    "aac",
    "flac",
    "opus",
    "ac3",
    "eac3",
]

ANIME_OTHER_TAGS = [
    "dual audio",
    "dual",
    "multi audio",
    "multi",
    "dub",
    "sub",
    "uncut",
    "remux",
]


def extract_anime_episode(filename: str) -> tuple[int | None, str, str]:
    """Extract episode number, title, and episode title."""
    patterns = [
        r"\bEpisode[\s._-]*(\d+)\b",
        r"\bEp[\s._-]*(\d+)\b",
        r"\bE(\d+)\b",
        r"\bS\d{1,2}E(\d+)\b",
        r"\b\d{1,2}x(\d+)\b",
    ]

    for pattern in patterns:
        match = re.search(pattern, filename, re.IGNORECASE)

        if match:
            episode = int(match.group(1))
            title = filename[: match.start()]
            episode_title = filename[match.end() :]

            return episode, title, episode_title

    standalone_pattern = r"(?<!\d)[-.\s]\[?(\d{1,4})\]?(?=[-.\s]|$)"

    matches = list(re.finditer(standalone_pattern, filename))

    for match in reversed(matches):
        number = int(match.group(1))

        if number in {480, 576, 720, 1080, 1440, 2160}:
            continue

        title = filename[: match.start()]
        episode_title = filename[match.end() :]

        return number, title, episode_title

    return None, filename, ""


def strip_anime_release_tags(filename: str) -> str:
    """Remove common anime release tags from a filename."""
    tags = [
        r"\b\d{3,4}p\b",
        r"\b(?:4k|8k)\b",
        r"\b(?:x264|x265|h264|h265|hevc|av1)\b",
        r"\b(?:bluray|brrip|webrip|web-dl|webdl|hdtv|dvdrip|dvd)\b",
        r"\b(?:aac|flac|opus|ac3|eac3)\b",
        r"\b(?:dual audio|dual|multi audio|multi|du)\b",
    ]

    for pattern in tags:
        filename = re.sub(pattern, "", filename, flags=re.IGNORECASE)

    filename = re.sub(r"\[[^\]]*\]", "", filename)
    filename = re.sub(r"\([^)]*\)", "", filename)

    # Collapse whitespace.
    filename = re.sub(r"\s+", " ", filename)

    # Collapse repeated separators.
    filename = re.sub(r"(?:\s*-\s*){2,}", " - ", filename)

    # Remove separators left at the beginning/end.
    filename = filename.strip(" .-_")

    return filename


class AnimeParse(TypedDict):
    title: str
    episode: int | None
    episode_title: str


def parse_anime_filename(filename: str) -> AnimeParse:
    """Extract useful information from an anime filename."""
    episode, title, episode_title = extract_anime_episode(filename)

    title = strip_anime_release_tags(title)
    episode_title = strip_anime_release_tags(episode_title)

    return {
        "title": title,
        "episode": episode,
        "episode_title": episode_title,
    }
