"""characterization tests for the pure parsing helpers (stage P0)."""

from __future__ import annotations

import pytest

from shownamer import utils
from shownamer.report import format_episode_ranges, format_ranges


def bug(ref: str) -> pytest.MarkDecorator:
    return pytest.mark.xfail(strict=True, reason=ref)


@pytest.mark.parametrize(
    ("stem", "expected"),
    [
        ("Show.Name.S01E01", ("Show Name", 1, 1)),
        ("Show.Name.S02E05.1080p.WEB-DL", ("Show Name", 2, 5)),
        ("show_name_s3e12", ("show name", 3, 12)),
        ("Show.Name.1x05.Title", ("Show Name", 1, 5)),
        ("Show Name E07", ("Show Name", 1, 7)),
    ],
)
def testShowParse(stem: str, expected: tuple[str, int, int]) -> None:
    info = utils.parse_filename(stem)
    assert info is not None
    assert (info["name"], info["season"], info["episode"]) == expected
    assert info["is_movie"] is False


def testShowParseNoMatch() -> None:
    assert utils.parse_filename("Just A Random Name") is None


@bug("C11: no boundary after episode digits")
def testShowEpisodeThreeDigits() -> None:
    info = utils.parse_filename("Show.Name.S01E105.720p")
    assert info is not None
    assert info["episode"] == 105


@bug("C15: dot replaced with space leaves a double space")
def testShowNameDoubleSpace() -> None:
    info = utils.parse_filename("Dr. Stone S01E01")
    assert info is not None
    assert info["name"] == "Dr Stone"


@bug("C19: resolution parsed as season x episode")
def testShowResolutionIsNotEpisode() -> None:
    assert utils.parse_filename("Show 1920x1080") is None


def testMovieParse() -> None:
    assert utils.parse_filename("The.Matrix.1999.1080p.BluRay", True) == {
        "name": "The Matrix",
        "year": "1999",
        "is_movie": True,
    }


def testMovieParseNoYear() -> None:
    assert utils.extract_title_and_year("Heat.1080p") == ("Heat", None)


@bug("C12: first year match wins")
def testMovieYearSequel() -> None:
    assert utils.extract_title_and_year("Blade.Runner.2049.2017.1080p") == (
        "Blade Runner 2049",
        "2017",
    )


@bug("C12: title that starts with a year gives an empty name")
def testMovieTitleStartsWithYear() -> None:
    assert utils.extract_title_and_year("2001.A.Space.Odyssey.1968") == (
        "2001 A Space Odyssey",
        "1968",
    )


@bug("C13: stray open paren left in the name (root of issue #4)")
def testMovieAlreadyRenamed() -> None:
    assert utils.extract_title_and_year("Movie 300 (2006)") == ("Movie 300", "2006")


@bug("C14: capitalize() lowercases acronyms")
def testMovieAcronym() -> None:
    assert utils.extract_title_and_year("US.Marshals.1998")[0] == "US Marshals"


def testTitleFallback() -> None:
    assert utils.extractTitleFallback("[www.site.com] - Heat.1995.1080p") == (
        "Heat",
        "1995",
    )
    assert utils.extractTitleFallback("Heat") == (None, None)


@pytest.mark.parametrize(
    ("stem", "title", "episode", "epTitle"),
    [
        ("[SubsPlease] Dr. Stone - 05 (1080p) [ABCD1234]", "Dr. Stone", 5, ""),
        ("[Grp] Show Episode 12 - The Title [720p]", "Show", 12, "The Title"),
        ("Show Name E07", "Show Name", 7, ""),
        ("Frieren - 1080p", "Frieren", None, ""),
    ],
)
def testAnimeParse(stem: str, title: str, episode: int | None, epTitle: str) -> None:
    assert utils.parse_anime_filename(stem) == {
        "title": title,
        "episode": episode,
        "episode_title": epTitle,
    }


@bug("A6: anime parser drops the season")
def testAnimeKeepsSeason() -> None:
    assert utils.parse_anime_filename("[Grp] Show S02E05 [1080p]").get("season") == 2


@bug("E5: separators in the anime title are not normalized")
def testAnimeTitleSeparators() -> None:
    assert utils.parse_anime_filename("Show.Name.S02E05.1080p")["title"] == "Show Name"


def testCleanShowName() -> None:
    assert utils.clean_show_name('a:b/c?"d', "_") == "a_b_c__d"
    assert utils.clean_show_name("a:b", "") == "ab"


def testValidateFormat() -> None:
    utils.validate_format("{name} S{season:02}E{episode:02} - {title}")
    with pytest.raises(ValueError, match="Invalid format specifier"):
        utils.validate_format("{name:>10}")


@pytest.mark.parametrize("format_str", ["{name", "name}", "{name:02"])
def testValidateFormatRejectsUnbalancedBraces(format_str: str) -> None:
    with pytest.raises(ValueError, match="Invalid format string"):
        utils.validate_format(format_str)


def testRanges() -> None:
    assert format_episode_ranges([1, 2, 3, 5, 7, 8]) == "1-3, 5, 7-8"
    assert format_episode_ranges([]) == ""
    assert format_ranges([1, 2, 4]) == "01-02, 04"
    assert format_ranges([]) == "None"
