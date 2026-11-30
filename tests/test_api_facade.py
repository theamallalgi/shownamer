"""The api facade exports provider names and no private ones."""

from __future__ import annotations

from shownamer import api


def test_every_exported_name_exists() -> None:
    assert all(hasattr(api, name) for name in api.__all__)


def test_private_provider_names_are_not_reexported() -> None:
    private = [
        name for name in vars(api) if name.startswith("_") and not name.startswith("__")
    ]

    assert private == []
