from dataclasses import FrozenInstanceError
from types import SimpleNamespace
from typing import Any

import pytest

from shownamer.model import MediaMode, ParsedMedia, resolve_mode


@pytest.mark.parametrize(
    ("mode", "name", "kwargs"),
    [
        ("show", "Breaking Bad", {"season": 1, "episode": 2}),
        ("movie", "Inception", {"year": "2010"}),
        (
            "anime",
            "Dr. Stone",
            {"episode": 5, "episode_title": "Stone World"},
        ),
    ],
)
def test_parsed_media(mode: MediaMode, name: str, kwargs: dict[str, Any]) -> None:
    media = ParsedMedia(
        mode=mode,
        name=name,
        raw_stem=name,
        **kwargs,
    )

    assert media.mode == mode
    assert media.name == name
    assert media.raw_stem == name
    assert media.episode_title == kwargs.get("episode_title")


def test_parsed_media_is_immutable():
    media = ParsedMedia(
        mode="show",
        name="Breaking Bad",
        raw_stem="Breaking.Bad.S01E01",
    )

    with pytest.raises(FrozenInstanceError):
        media.name = "Something Else"  # pyright: ignore[reportAttributeAccessIssue]


@pytest.mark.parametrize(
    ("movie", "anime", "expected"),
    [
        (False, False, "show"),
        (True, False, "movie"),
        (False, True, "anime"),
    ],
)
def test_resolve_mode(movie: bool, anime: bool, expected: str) -> None:
    args: Any = SimpleNamespace(movie=movie, anime=anime)

    assert resolve_mode(args) == expected
