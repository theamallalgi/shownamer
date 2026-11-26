from shownamer.model import MediaMode, ParsedMedia
from shownamer.parsing.anime import parse_anime_filename
from shownamer.parsing.movie import extract_title_and_year
from shownamer.parsing.show import parse_filename


def parse_media(raw_stem: str, mode: MediaMode) -> ParsedMedia | None:
    if mode == "movie":
        name, year = extract_title_and_year(raw_stem)
        return ParsedMedia(
            mode="movie",
            name=name,
            raw_stem=raw_stem,
            year=year,
        )

    if mode == "anime":
        parsed = parse_anime_filename(raw_stem)
        return ParsedMedia(
            mode="anime",
            name=parsed["title"],
            raw_stem=raw_stem,
            episode=parsed["episode"],
            episode_title=parsed["episode_title"],
        )

    if mode == "show":
        parsed = parse_filename(raw_stem)
        if parsed is None:
            return None

        return ParsedMedia(
            mode="show",
            name=parsed["name"],
            raw_stem=raw_stem,
            season=parsed["season"],
            episode=parsed["episode"],
        )

    raise ValueError(f"Unsupported media mode: {mode}")
