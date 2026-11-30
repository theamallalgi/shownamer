from __future__ import annotations

import re

COMMON_TAGS = [
    "1080p",
    "720p",
    "2160p",
    "x264",
    "x265",
    "bluray",
    "brrip",
    "webrip",
    "hdrip",
    "dvdrip",
    "web-dl",
    "hdtv",
    "unrated",
    "extended",
    "proper",
    "limited",
]


def clean_filename_movie(filename: str) -> str:
    name = re.sub(r"[._\-]+", " ", filename)
    name = re.sub(r"\s+", " ", name).strip()
    for tag in COMMON_TAGS:
        name = re.sub(rf"\b{tag}\b", "", name, flags=re.IGNORECASE)
    name = re.sub(r"\s+", " ", name).strip()
    name = " ".join(word.capitalize() for word in name.split())
    return name


def extract_title_and_year(filename: str) -> tuple[str, str | None]:
    name = clean_filename_movie(filename)
    years = re.findall(r"(19\d{2}|20\d{2})", name)
    year = years[0] if years else None
    if year:
        name = name.split(year)[0].strip()
    return name, year


def extractTitleFallback(raw: str) -> tuple[str | None, str | None]:
    years = re.findall(r"(19\d{2}|20\d{2})", raw)
    if not years:
        return None, None

    year = years[0]
    before_year = raw.split(year)[0]

    # strip leading domain/site junk: e.g. "[www.site.com] - " or "www.site.com - "
    # INFO: \u2013 is the en dash; `re` reads the escape, so matching is unchanged.
    before_year = re.sub(r"^.*?(?:[-\u2013]\s*|\]\s*|\)\s*)", "", before_year)
    before_year = re.sub(r"[._\-\(\)]+", " ", before_year)
    before_year = re.sub(r"\s+", " ", before_year).strip()

    for tag in COMMON_TAGS:
        before_year = re.sub(rf"\b{tag}\b", "", before_year, flags=re.IGNORECASE)

    title = " ".join(word.capitalize() for word in before_year.split()).strip()

    return (title if title else None), year
