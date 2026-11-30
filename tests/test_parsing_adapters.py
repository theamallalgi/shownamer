import pytest

from shownamer.model import MediaMode, ParsedMedia
from shownamer.parsing.adapters import parse_media


@pytest.mark.parametrize(
    ("mode", "raw_stem", "expected"),
    [
        (
            "show",
            "Breaking.Bad.S01E02",
            ParsedMedia(
                mode="show",
                name="Breaking Bad",
                raw_stem="Breaking.Bad.S01E02",
                season=1,
                episode=2,
            ),
        ),
        (
            "movie",
            "Inception.2010",
            ParsedMedia(
                mode="movie",
                name="Inception",
                raw_stem="Inception.2010",
                year="2010",
            ),
        ),
        (
            "anime",
            "[Group] Dr. Stone - 05 [1080p]",
            ParsedMedia(
                mode="anime",
                name="Dr. Stone",
                raw_stem="[Group] Dr. Stone - 05 [1080p]",
                episode=5,
                episode_title="",
            ),
        ),
    ],
)
def test_parse_media(mode: MediaMode, raw_stem: str, expected: ParsedMedia) -> None:
    assert parse_media(raw_stem, mode) == expected


def test_parse_media_returns_none_for_unrecognized_show():
    assert parse_media("random_filename", "show") is None


def test_parse_media_rejects_unknown_mode():
    with pytest.raises(ValueError, match="Unsupported media mode"):
        parse_media("filename", "unknown")  # pyright: ignore[reportArgumentType]
