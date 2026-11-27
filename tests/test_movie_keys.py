from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from shownamer import api
from shownamer.metadata import resolve_movie_keys


def make_args(tmdb: str | None = None, omdb: str | None = None) -> Any:
    return SimpleNamespace(tmdb_api_key=tmdb, api_key=omdb)


@pytest.fixture
def consulted(monkeypatch: Any) -> list[str]:
    """Patch every key source and record which ones were consulted."""
    calls: list[str] = []

    def source(name: str, value: str) -> Any:
        def get() -> str:
            calls.append(name)
            return value

        return get

    monkeypatch.setattr(api, "get_tmdb_key", source("prompt-tmdb", "prompted-tmdb"))
    monkeypatch.setattr(api, "get_omdb_key", source("prompt-omdb", "prompted-omdb"))
    monkeypatch.setattr(
        api, "get_stored_tmdb_key", source("stored-tmdb", "stored-tmdb-key")
    )
    monkeypatch.setattr(
        api, "get_stored_omdb_key", source("stored-omdb", "stored-omdb-key")
    )

    return calls


def test_omdb_key_only_never_prompts(consulted: list[str]) -> None:
    args = make_args(omdb="cli-omdb")

    resolve_movie_keys(args)

    assert args.api_key == "cli-omdb"
    assert args.tmdb_api_key == "stored-tmdb-key"
    assert consulted == ["stored-tmdb"]


def test_tmdb_key_only_never_prompts(consulted: list[str]) -> None:
    args = make_args(tmdb="cli-tmdb")

    resolve_movie_keys(args)

    assert args.tmdb_api_key == "cli-tmdb"
    assert args.api_key == "stored-omdb-key"
    assert consulted == ["stored-omdb"]


def test_both_cli_keys_consult_nothing(consulted: list[str]) -> None:
    args = make_args(tmdb="cli-tmdb", omdb="cli-omdb")

    resolve_movie_keys(args)

    assert args.tmdb_api_key == "cli-tmdb"
    assert args.api_key == "cli-omdb"
    assert consulted == []


def test_no_cli_keys_prompts_once_each_in_order(consulted: list[str]) -> None:
    args = make_args()

    resolve_movie_keys(args)

    assert args.tmdb_api_key == "prompted-tmdb"
    assert args.api_key == "prompted-omdb"
    assert consulted == ["prompt-tmdb", "prompt-omdb"]
