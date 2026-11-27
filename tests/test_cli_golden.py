"""Golden CLI output tests using deterministic metadata."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

from shownamer import __main__ as cli
from shownamer import core, renamer


def prepare_show(
    monkeypatch: Any,
    tmp_path: Path,
) -> Path:
    source = tmp_path / "Doctor.Who.S01E01.1080p.mkv"
    source.touch()

    monkeypatch.setattr(
        core.api,
        "search_media",
        lambda name, media_type: {
            "id": 82,
            "name": "Doctor Who",
            "premiered": "2005-03-26",
        },
    )

    monkeypatch.setattr(
        core.api,
        "get_episode_by_number",
        lambda show_id, season, episode: {
            "name": "Rose",
        },
    )

    return source


def run_cli(
    monkeypatch: Any,
    capsys: Any,
    *args: str,
) -> str:
    monkeypatch.setattr(
        sys,
        "argv",
        ["shownamer", *args],
    )

    cli.main()

    return capsys.readouterr().out


def test_show_dry_run_output(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    source = prepare_show(monkeypatch, tmp_path)

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--dry-run",
        "--ext",
        "mkv",
    )

    assert output == (
        "[rename] 'Doctor.Who.S01E01.1080p.mkv' → 'Doctor Who S01E01 - Rose.mkv'\n"
    )

    assert source.exists()


def test_show_title_dry_run_output(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    prepare_show(monkeypatch, tmp_path)

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--dry-run",
        "--title",
        "--ext",
        "mkv",
    )

    assert output == (
        "[rename] 'Doctor.Who.S01E01.1080p.mkv' "
        "→ 'Doctor Who S01E01 - Rose.mkv'\n"
        "  → [title] Would embed: S01xE01 - Rose\n"
    )


def test_show_custom_format_output(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    prepare_show(monkeypatch, tmp_path)

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--dry-run",
        "--ext",
        "mkv",
        "--format",
        "{name} - {year} - S{season:02}E{episode:02} - {title}",
    )

    assert output == (
        "[rename] 'Doctor.Who.S01E01.1080p.mkv' "
        "→ 'Doctor Who - 2005 - S01E01 - Rose.mkv'\n"
    )


def test_show_name_output(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    source = tmp_path / "Doctor.Who.S01E01.1080p.mkv"
    source.touch()

    monkeypatch.setattr(
        core.api,
        "search_media",
        lambda name, media_type: {
            "id": 82,
            "name": "Doctor Who",
            "premiered": "2005-03-26",
            "status": "Running",
            "genres": ["Drama", "Science-Fiction"],
            "language": "English",
            "network": {
                "country": {"name": "United Kingdom"},
            },
            "runtime": 45,
            "rating": {"average": 8.6},
            "summary": "<p>A Time Lord travels through time.</p>",
        },
    )

    monkeypatch.setattr(
        core.api,
        "get_show_episodes",
        lambda show_id: [
            {"season": 1, "number": 1},
        ],
    )

    monkeypatch.setattr(
        core.api,
        "get_show_cast",
        lambda show_id: [
            {"person": {"name": "Christopher Eccleston"}},
            {"person": {"name": "Billie Piper"}},
        ],
    )

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--name",
        "--ext",
        "mkv",
    )

    assert output == (
        "Show Name: Doctor Who\n"
        "Premiered: 2005\n"
        "Status: Running\n"
        "Genres: Drama, Science-Fiction\n"
        "Language: English\n"
        "Country: United Kingdom\n"
        "Runtime: 45 min\n"
        "Main Cast: Christopher Eccleston, Billie Piper\n"
        "Rating: 8.6\n"
        "Summary: A Time Lord travels through time.\n"
        "Total Seasons: 1\n"
        "Total Episodes: 1\n"
        "\t\n"
        "Local Collection Status:\n"
        "[✓] Season 01: 1 / 1 (Complete)\n"
        "\n"
        "Missing Seasons: None\n"
        "\n"
        "Collection Summary:\n"
        "Seasons Present: 1 / 1\n"
        "Episodes Present: 1 / 1\n"
        "Collection Complete\n"
        "---\n"
        "\n"
    )

    assert source.exists()


def test_movie_dry_run_output(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    source = tmp_path / "Inception.2010.1080p.mkv"
    source.touch()

    monkeypatch.setattr(
        core.api,
        "get_stored_omdb_key",
        lambda: None,
    )

    monkeypatch.setattr(
        core.api,
        "fetch_tmdb_metadata",
        lambda title, year, api_key, omdb_api_key: {
            "Title": "Inception",
            "Year": "2010",
            "Director": "Christopher Nolan",
            "Genre": "Action, Science Fiction",
        },
    )

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--movie",
        "--tmdb-api-key",
        "test-key",
        "--dry-run",
        "--ext",
        "mkv",
    )

    assert output == ("[rename] 'Inception.2010.1080p.mkv' → 'Inception (2010).mkv'\n")

    assert source.exists()


def test_movie_custom_format_output(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    source = tmp_path / "Inception.2010.1080p.mkv"
    source.touch()

    monkeypatch.setattr(
        core.api,
        "get_stored_omdb_key",
        lambda: None,
    )

    monkeypatch.setattr(
        core.api,
        "fetch_tmdb_metadata",
        lambda title, year, api_key, omdb_api_key: {
            "Title": "Inception",
            "Year": "2010",
            "Director": "Christopher Nolan, Someone Else",
            "Genre": "Action, Science Fiction",
        },
    )

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--movie",
        "--tmdb-api-key",
        "test-key",
        "--dry-run",
        "--ext",
        "mkv",
        "--format",
        "{name} - {year} - {director} - {genre}",
    )

    assert output == (
        "[rename] 'Inception.2010.1080p.mkv' "
        "→ 'Inception - 2010 - Christopher Nolan - Action.mkv'\n"
    )

    assert source.exists()


def test_movie_name_output(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    source = tmp_path / "Inception.2010.1080p.mkv"
    source.touch()

    monkeypatch.setattr(
        core.api,
        "get_stored_omdb_key",
        lambda: None,
    )

    monkeypatch.setattr(
        core.api,
        "fetch_tmdb_metadata",
        lambda title, year, api_key, omdb_api_key: {
            "Title": "Inception",
            "Year": "2010",
            "Tagline": "Your mind is the scene of the crime.",
            "Director": "Christopher Nolan",
            "Genre": "Action, Science Fiction",
            "Runtime": "148 min",
            "Rated": "PG-13",
            "Released": "16 Jul 2010",
            "Writer": "Christopher Nolan",
            "Actors": "Leonardo DiCaprio, Joseph Gordon-Levitt",
            "Plot": "A thief enters people's dreams to steal secrets.",
            "Language": "English",
            "Country": "United States",
            "Collection": "N/A",
            "Awards": "Won 4 Oscars",
            "imdbRating": "8.8",
            "BoxOffice": "$292,587,330",
            "Production": "Warner Bros.",
        },
    )

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--movie",
        "--name",
        "--tmdb-api-key",
        "test-key",
        "--ext",
        "mkv",
    )

    assert output == (
        "Movie Name: Inception\n"
        "Filename: Inception.2010.1080p.mkv\n"
        "Year: 2010\n"
        "Tagline: Your mind is the scene of the crime.\n"
        "Director(s): Christopher Nolan\n"
        "Genre(s): Action, Science Fiction\n"
        "Runtime: 148 min\n"
        "Rated: PG-13\n"
        "Released: 16 Jul 2010\n"
        "Writer(s): Christopher Nolan\n"
        "Main Cast: Leonardo DiCaprio, Joseph Gordon-Levitt\n"
        "Plot: A thief enters people's dreams to steal secrets.\n"
        "Language(s): English\n"
        "Country: United States\n"
        "Awards: Won 4 Oscars\n"
        "IMDb Rating: 8.8\n"
        "Box Office: $292,587,330\n"
        "Production/Studio: Warner Bros.\n"
        "---\n"
        "\n"
    )

    assert source.exists()


def prepare_anime(
    monkeypatch: Any,
    tmp_path: Path,
) -> Path:
    source = tmp_path / "[Grp] Dr. Stone - 05 [1080p].mkv"
    source.touch()

    monkeypatch.setattr(
        renamer,
        "get_anime_metadata",
        lambda title, episode: {
            "title": "Dr. Stone",
            "year": "2019",
            "episode": 5,
            "episode_title": "The Stone World",
        },
    )
    return source


def test_anime_dry_run_output(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    source = prepare_anime(monkeypatch, tmp_path)

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--anime",
        "--dry-run",
        "--ext",
        "mkv",
    )

    assert output == (
        "[rename] '[Grp] Dr. Stone - 05 [1080p].mkv' "
        "→ 'Dr. Stone - 05. The Stone World.mkv'\n"
    )

    assert source.exists()


def test_anime_custom_format_output(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    source = prepare_anime(monkeypatch, tmp_path)

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--anime",
        "--dry-run",
        "--ext",
        "mkv",
        "--format",
        "{title} - Episode {episode:02} - {episode_title}",
    )

    assert output == (
        "[rename] '[Grp] Dr. Stone - 05 [1080p].mkv' "
        "→ 'Dr. Stone - Episode 05 - The Stone World.mkv'\n"
    )

    assert source.exists()


def test_anime_title_flag_embeds_title(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    source = prepare_anime(monkeypatch, tmp_path)

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--anime",
        "--title",
        "--dry-run",
        "--ext",
        "mkv",
    )

    assert output == (
        "[rename] '[Grp] Dr. Stone - 05 [1080p].mkv' "
        "→ 'Dr. Stone - 05. The Stone World.mkv'\n"
        "  → [title] Would embed: S01xE05 - The Stone World\n"
    )

    assert source.exists()


def test_anime_title_with_custom_format(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    prepare_anime(monkeypatch, tmp_path)

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--anime",
        "--title",
        "--dry-run",
        "--ext",
        "mkv",
        "--format",
        "{title} - {episode:02}",
    )

    assert output == (
        "[rename] '[Grp] Dr. Stone - 05 [1080p].mkv' → 'Dr. Stone - 05.mkv'\n"
        "  → [title] Would embed: Dr. Stone - 05\n"
    )


def test_anime_title_skipped_when_unresolved(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    prepare_anime(monkeypatch, tmp_path)

    monkeypatch.setattr(
        renamer,
        "get_anime_metadata",
        lambda title, episode: None,
    )

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--anime",
        "--title",
        "--dry-run",
        "--ext",
        "mkv",
    )

    assert output == ""


def test_anime_accepts_show_format_placeholders(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    prepare_anime(monkeypatch, tmp_path)

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--anime",
        "--dry-run",
        "--ext",
        "mkv",
        "--format",
        "{name} S{season:02}E{episode:02}",
    )

    assert output == (
        "[rename] '[Grp] Dr. Stone - 05 [1080p].mkv' → 'Dr. Stone S01E05.mkv'\n"
    )


def test_anime_year_placeholder(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    prepare_anime(monkeypatch, tmp_path)

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--anime",
        "--dry-run",
        "--ext",
        "mkv",
        "--format",
        "{name} ({year}) - {episode:02}",
    )

    assert output == (
        "[rename] '[Grp] Dr. Stone - 05 [1080p].mkv' → 'Dr. Stone (2019) - 05.mkv'\n"
    )


def test_anime_year_placeholder_missing(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    prepare_anime(monkeypatch, tmp_path)

    monkeypatch.setattr(
        renamer,
        "get_anime_metadata",
        lambda title, episode: {
            "title": "Dr. Stone",
            "year": None,
            "episode": 5,
            "episode_title": "The Stone World",
        },
    )

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--anime",
        "--dry-run",
        "--ext",
        "mkv",
        "--format",
        "{name} ({year}) - {episode:02}",
    )

    assert output == (
        "[rename] '[Grp] Dr. Stone - 05 [1080p].mkv' → 'Dr. Stone (N/A) - 05.mkv'\n"
    )


def test_movie_title_dry_run_output(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    source = tmp_path / "Inception.2010.1080p.mkv"
    source.touch()

    monkeypatch.setattr(
        core.api,
        "get_stored_omdb_key",
        lambda: None,
    )
    monkeypatch.setattr(
        core.api,
        "fetch_tmdb_metadata",
        lambda title, year, api_key, omdb_api_key: {
            "Title": "Inception",
            "Year": "2010",
        },
    )

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--movie",
        "--tmdb-api-key",
        "test-key",
        "--title",
        "--dry-run",
        "--ext",
        "mkv",
    )

    assert output == (
        "[rename] 'Inception.2010.1080p.mkv' → 'Inception (2010).mkv'\n"
        "  → [title] Would embed: Inception (2010)\n"
    )
    assert source.exists()


def test_anime_name_mode_uses_show_parser(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    prepare_anime(monkeypatch, tmp_path)

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--anime",
        "--name",
        "--ext",
        "mkv",
    )

    # Current behavior: --name ignores --anime and uses the show parser.
    assert output == ""


def test_movie_and_anime_are_mutually_exclusive(capsys: Any) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--movie", "--anime"])

    assert exc.value.code == 2
    assert "--movie and --anime cannot be used together" in capsys.readouterr().err


# Characterization of the current --verbose skip and lookup failure messages.
# Skip messages follow the "[skip] <Reason>: '<subject>'" convention.


def test_verbose_show_unparseable(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    (tmp_path / "random_name.mkv").touch()

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--dry-run",
        "--verbose",
        "--ext",
        "mkv",
    )

    assert output == (
        "Processing: random_name.mkv\n[skip] Cannot parse filename: 'random_name.mkv'\n"
    )


def test_verbose_show_not_found(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    (tmp_path / "Doctor.Who.S01E01.1080p.mkv").touch()

    monkeypatch.setattr(
        core.api,
        "search_media",
        lambda name, media_type: None,
    )

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--dry-run",
        "--verbose",
        "--ext",
        "mkv",
    )

    assert output == (
        "Processing: Doctor.Who.S01E01.1080p.mkv\n"
        "[skip] Show not found: 'Doctor Who'\n"
        "[skip] No new name generated: 'Doctor.Who.S01E01.1080p.mkv'\n"
    )


def test_verbose_episode_not_found(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    (tmp_path / "Doctor.Who.S01E01.1080p.mkv").touch()

    monkeypatch.setattr(
        core.api,
        "search_media",
        lambda name, media_type: {"id": 82, "name": "Doctor Who"},
    )

    monkeypatch.setattr(
        core.api,
        "get_episode_by_number",
        lambda show_id, season, episode: None,
    )

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--dry-run",
        "--verbose",
        "--ext",
        "mkv",
    )

    assert output == (
        "Processing: Doctor.Who.S01E01.1080p.mkv\n"
        "[skip] Episode not found: S01E01 of 'Doctor Who'\n"
        "[skip] No new name generated: 'Doctor.Who.S01E01.1080p.mkv'\n"
    )


def test_verbose_movie_not_found(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    (tmp_path / "Inception.2010.1080p.mkv").touch()

    monkeypatch.setattr(
        renamer,
        "resolve_movie_metadata",
        lambda name, year, raw, args: None,
    )

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--movie",
        "--tmdb-api-key",
        "test-key",
        "--api-key",
        "test-key",
        "--dry-run",
        "--verbose",
        "--ext",
        "mkv",
    )

    assert output == (
        "Processing: Inception.2010.1080p.mkv\n"
        "[skip] Movie not found: 'Inception'\n"
        "[skip] No new name generated: 'Inception.2010.1080p.mkv'\n"
    )


def test_verbose_anime_episode_not_detected(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    (tmp_path / "[Grp] Dr. Stone [1080p].mkv").touch()

    # INFO: guard against a network call if the parser unexpectedly finds an episode.
    monkeypatch.setattr(
        renamer,
        "get_anime_metadata",
        lambda title, episode: None,
    )

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--anime",
        "--dry-run",
        "--verbose",
        "--ext",
        "mkv",
    )

    assert output == (
        "Processing: [Grp] Dr. Stone [1080p].mkv\n"
        "[skip] Episode not detected: '[Grp] Dr. Stone [1080p].mkv'\n"
        "[skip] No new name generated: '[Grp] Dr. Stone [1080p].mkv'\n"
    )


def test_verbose_anime_metadata_not_found(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    (tmp_path / "[Grp] Dr. Stone - 05 [1080p].mkv").touch()

    monkeypatch.setattr(
        renamer,
        "get_anime_metadata",
        lambda title, episode: None,
    )

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--anime",
        "--dry-run",
        "--verbose",
        "--ext",
        "mkv",
    )

    assert output == (
        "Processing: [Grp] Dr. Stone - 05 [1080p].mkv\n"
        "[skip] Anime metadata not found: '[Grp] Dr. Stone - 05 [1080p].mkv'\n"
        "[skip] No new name generated: '[Grp] Dr. Stone - 05 [1080p].mkv'\n"
    )


def test_movie_omdb_key_only_does_not_prompt_for_tmdb(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    source = tmp_path / "Inception.2010.1080p.mkv"
    source.touch()

    def no_prompt(prompt: str = "") -> str:
        raise AssertionError(f"unexpected prompt: {prompt}")

    monkeypatch.setattr("builtins.input", no_prompt)
    monkeypatch.setattr(core.api, "get_stored_tmdb_key", lambda: None)
    monkeypatch.setattr(core.api, "get_stored_omdb_key", lambda: None)
    monkeypatch.setattr(
        core.api,
        "fetch_omdb_metadata",
        lambda title, year, api_key: {
            "Title": "Inception",
            "Year": "2010",
            "Director": "Christopher Nolan",
            "Genre": "Action, Science Fiction",
        },
    )

    output = run_cli(
        monkeypatch,
        capsys,
        "--dir",
        str(tmp_path),
        "--movie",
        "--api-key",
        "test-key",
        "--dry-run",
        "--ext",
        "mkv",
    )

    assert output == ("[rename] 'Inception.2010.1080p.mkv' → 'Inception (2010).mkv'\n")
    assert source.exists()
