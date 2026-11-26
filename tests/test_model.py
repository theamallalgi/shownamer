from dataclasses import FrozenInstanceError

import pytest

from shownamer.model import ParsedMedia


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
def test_parsed_media(mode, name, kwargs):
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
        media.name = "Something Else"
