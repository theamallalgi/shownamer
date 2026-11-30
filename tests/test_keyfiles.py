"""API key files are private to the owner."""

from __future__ import annotations

import os
import stat
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from shownamer.providers import omdb, tmdb

pytestmark = pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX file modes only",
)

KeyProvider = tuple[
    Path,
    Callable[[], str | None],
    Callable[[], str | None],
]


@pytest.fixture(params=["omdb", "tmdb"])
def provider(
    request: Any,
    monkeypatch: Any,
    tmp_path: Path,
) -> KeyProvider:
    key_file = tmp_path / "key"

    if request.param == "omdb":
        monkeypatch.setattr(omdb, "OMDB_KEY_FILE", key_file)
        monkeypatch.setattr(omdb._omdb_key_cache, "checked", False)
        monkeypatch.setattr(omdb._omdb_key_cache, "key", None)
        return key_file, omdb.get_omdb_key, omdb.get_stored_omdb_key

    monkeypatch.setattr(tmdb, "TMDB_KEY_FILE", key_file)
    monkeypatch.setattr(tmdb._tmdb_key_cache, "checked", False)
    monkeypatch.setattr(tmdb._tmdb_key_cache, "key", None)
    return key_file, tmdb.get_tmdb_key, tmdb.get_stored_tmdb_key


def mode_of(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def test_prompted_key_is_saved_owner_only(
    provider: KeyProvider,
    monkeypatch: Any,
) -> None:
    key_file, get_key, _ = provider
    monkeypatch.setattr("builtins.input", lambda prompt="": "abc")

    assert get_key() == "abc"
    assert key_file.read_text() == "abc"
    assert mode_of(key_file) == 0o600


def test_skipped_prompt_is_not_repeated(
    provider: KeyProvider,
    monkeypatch: Any,
) -> None:
    _, get_key, _ = provider
    answers = iter(["n"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))

    assert get_key() is None
    # INFO: a second prompt would raise StopIteration from the exhausted iterator.
    assert get_key() is None


def test_loose_key_file_is_tightened_when_read(provider: KeyProvider) -> None:
    key_file, get_key, _ = provider
    key_file.write_text("abc")
    key_file.chmod(0o644)

    assert get_key() == "abc"
    assert mode_of(key_file) == 0o600


def test_loose_key_file_is_tightened_by_stored_read(
    provider: KeyProvider,
) -> None:
    key_file, _, get_stored_key = provider
    key_file.write_text("abc")
    key_file.chmod(0o666)

    assert get_stored_key() == "abc"
    assert mode_of(key_file) == 0o600


def test_stricter_key_file_mode_is_kept(provider: KeyProvider) -> None:
    key_file, get_key, _ = provider
    key_file.write_text("abc")
    key_file.chmod(0o400)

    assert get_key() == "abc"
    assert mode_of(key_file) == 0o400


def test_empty_key_file_keeps_existing_behavior(provider: KeyProvider) -> None:
    key_file, get_key, get_stored_key = provider
    key_file.write_text("  \n")

    assert get_key() == ""
    assert get_stored_key() is None
