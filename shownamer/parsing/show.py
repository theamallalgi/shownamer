from __future__ import annotations

import re
from string import Formatter
from typing import Literal, TypedDict, overload

ILLEGAL_CHARS = r'[\x00<>:"/\\|?*]'


class ShowParse(TypedDict):
    name: str
    season: int
    episode: int
    is_movie: bool


class MovieParse(TypedDict):
    name: str
    year: str | None
    is_movie: bool


@overload
def parse_filename(
    filename: str, is_movie: Literal[False] = False
) -> ShowParse | None: ...


@overload
def parse_filename(filename: str, is_movie: Literal[True]) -> MovieParse: ...


@overload
def parse_filename(filename: str, is_movie: bool) -> ShowParse | MovieParse | None: ...


def parse_filename(
    filename: str, is_movie: bool = False
) -> ShowParse | MovieParse | None:
    if is_movie:
        from .movie import extract_title_and_year

        title, year = extract_title_and_year(filename)
        return {"name": title, "year": year, "is_movie": True}

    patterns = [
        re.compile(r"^(.*?)(?:S(\d{1,2})E(\d{1,2}))", re.IGNORECASE),
        re.compile(r"^(.*?)(?:(\d{1,2})x(\d{1,2}))", re.IGNORECASE),
        re.compile(r"^(.*?)(?:E(\d{1,2}))", re.IGNORECASE),
    ]

    for pattern in patterns:
        match = pattern.match(filename)
        if match:
            name = match.group(1).replace(".", " ").replace("_", " ").strip()
            if len(match.groups()) == 3:
                season = int(match.group(2))
                episode = int(match.group(3))
            else:
                season = 1
                episode = int(match.group(2))
            return {
                "name": name,
                "season": season,
                "episode": episode,
                "is_movie": False,
            }

    return None


def clean_show_name(name: str, subst_char: str = "_") -> str:
    return re.sub(ILLEGAL_CHARS, subst_char, name)


def validate_format(format_str: str) -> None:
    # INFO: str.format raises ValueError on unbalanced braces ("{name",
    # "name}"). parse() finds that with the same parser and formats nothing,
    # so the error is reported before any lookup.
    try:
        list(Formatter().parse(format_str))
    except ValueError as e:
        raise ValueError(f"Invalid format string: {e}") from e

    field_pattern = re.compile(
        r"\{(?P<field_name>\w+)"
        r"(?P<format_spec>:[^{}]+)?"
        r"(?P<conversion>![^{}]+)?\}"
    )

    for match in field_pattern.finditer(format_str):
        format_spec = match.group("format_spec")

        if format_spec and not re.fullmatch(r":0\d+", format_spec):
            raise ValueError(f"Invalid format specifier: {format_spec}")
