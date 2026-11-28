"""Deterministic API tests using local response fixtures."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from shownamer import api
from shownamer.providers import tvmaze

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> Any:
    with (FIXTURES / name).open(encoding="utf-8") as file:
        return json.load(file)


class MockResponse:
    def __init__(self, data: Any) -> None:
        self.data = data

    def json(self) -> Any:
        return self.data

    def raise_for_status(self) -> None:
        pass


def test_tmdb_metadata(monkeypatch: Any) -> None:
    search_data = load_fixture("tmdb_search.json")
    movie_data = load_fixture("tmdb_movie.json")
    calls: list[tuple[str, dict[str, Any]]] = []

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        calls.append((url, kwargs))

        if url.endswith("/search/movie"):
            return MockResponse(search_data)

        if url.endswith("/movie/27205"):
            return MockResponse(movie_data)

        raise AssertionError(f"Unexpected request: {url}")

    monkeypatch.setattr(api.requests, "get", mock_get)

    result = api.fetch_tmdb_metadata(
        "Inception",
        year="2010",
        api_key="test-key",
    )

    assert result is not None
    assert result["Source"] == "tmdb"
    assert result["Title"] == "Inception"
    assert result["Year"] == "2010"
    assert result["Tagline"] == "Your mind is the scene of the crime."
    assert result["Director"] == "Christopher Nolan"
    assert result["Writer"] == "Christopher Nolan"
    assert result["Actors"] == ("Leonardo DiCaprio, Joseph Gordon-Levitt, Elliot Page")
    assert result["Genre"] == "Action, Science Fiction"
    assert result["Runtime"] == "148 min"
    assert result["Rated"] == "PG-13"
    assert result["Country"] == "United States of America"
    assert result["Production"] == "Warner Bros."
    assert result["Collection"] == "N/A"
    assert result["imdbRating"] == "8.4"
    assert result["BoxOffice"] == "$839,000,000"

    assert len(calls) == 2
    assert calls[0][1]["params"]["query"] == "Inception"
    assert calls[0][1]["params"]["year"] == "2010"
    assert calls[1][1]["params"]["append_to_response"] == (
        "credits,release_dates,external_ids"
    )


def test_tmdb_no_search_results(monkeypatch: Any) -> None:
    calls = 0

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        nonlocal calls
        calls += 1
        return MockResponse({"results": []})

    monkeypatch.setattr(api.requests, "get", mock_get)

    result = api.fetch_tmdb_metadata("Unknown Movie", api_key="test-key")

    assert result is None
    assert calls == 1


def test_tvmaze_search(monkeypatch: Any) -> None:
    search_data = load_fixture("tvmaze_search.json")
    calls: list[tuple[str, dict[str, Any]]] = []

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        calls.append((url, kwargs))
        return MockResponse(search_data)

    monkeypatch.setattr(tvmaze._session, "get", mock_get)

    result = api.search_media("Doctor Who")

    assert result is not None
    assert result["id"] == 82
    assert result["name"] == "Doctor Who"

    assert len(calls) == 1
    assert calls[0][0] == f"{api.BASE_URL}/search/shows"
    assert calls[0][1]["params"] == {"q": "Doctor Who"}
    assert calls[0][1]["timeout"] == (5, 10)


def test_tvmaze_episode_lookup(monkeypatch: Any) -> None:
    episode_data = load_fixture("tvmaze_episode.json")
    calls: list[tuple[str, dict[str, Any]]] = []

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        calls.append((url, kwargs))
        return MockResponse(episode_data)

    monkeypatch.setattr(tvmaze._session, "get", mock_get)

    result = api.get_episode_by_number("82", 1, 1)

    assert result is not None
    assert result["name"] == "Rose"
    assert result["season"] == 1
    assert result["number"] == 1

    assert len(calls) == 1
    assert calls[0][0] == f"{api.BASE_URL}/shows/82/episodebynumber"
    assert calls[0][1]["params"] == {
        "season": 1,
        "number": 1,
    }
    assert calls[0][1]["timeout"] == (5, 10)


def test_tvmaze_list_requests_use_timeout(monkeypatch: Any) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        calls.append((url, kwargs))
        return MockResponse([])

    monkeypatch.setattr(tvmaze._session, "get", mock_get)

    assert api.get_show_episodes("82") == []
    assert api.get_show_cast("82") == []

    assert [url for url, _ in calls] == [
        f"{api.BASE_URL}/shows/82/episodes",
        f"{api.BASE_URL}/shows/82/cast",
    ]
    assert all(kwargs["timeout"] == (5, 10) for _, kwargs in calls)


def test_kitsu_search_anime(monkeypatch: Any) -> None:
    search_data = load_fixture("kitsu_search.json")
    calls: list[tuple[str, dict[str, Any]]] = []

    monkeypatch.setattr(api, "_anime_search_cache", {})

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        calls.append((url, kwargs))
        return MockResponse(search_data)

    monkeypatch.setattr(api.requests, "get", mock_get)

    result = api.search_anime("Naruto")

    assert len(result) == 1
    assert result[0]["id"] == "1"
    assert result[0]["title"] == "Naruto"
    assert result[0]["type"] == "TV"
    assert result[0]["episodes"] == 220
    assert result[0]["year"] == "2002"

    assert len(calls) == 1
    assert calls[0][0] == f"{api.KITSU_URL}/anime"
    assert calls[0][1]["params"] == {
        "filter[text]": "Naruto",
        "page[limit]": 5,
    }
    assert calls[0][1]["timeout"] == (5, 10)


def test_kitsu_get_anime_episode(monkeypatch: Any) -> None:
    episode_data = load_fixture("kitsu_episode.json")
    calls: list[tuple[str, dict[str, Any]]] = []

    monkeypatch.setattr(api, "_anime_episode_cache", {})

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        calls.append((url, kwargs))
        return MockResponse(episode_data)

    monkeypatch.setattr(api.requests, "get", mock_get)

    result = api.get_anime_episode("1", 1)

    assert result == {
        "number": 1,
        "title": "Enter: The Land of Waves!",
    }

    assert len(calls) == 1
    assert calls[0][0] == f"{api.KITSU_URL}/anime/1/episodes"
    assert calls[0][1]["params"] == {
        "filter[number]": 1,
        "page[limit]": 1,
    }
    assert calls[0][1]["timeout"] == (5, 10)


def test_kitsu_search_anime_without_start_date(monkeypatch: Any) -> None:
    search_data = load_fixture("kitsu_search.json")
    del search_data["data"][0]["attributes"]["startDate"]

    # INFO: unique query, because the Kitsu search cache is keyed by query.
    monkeypatch.setattr(
        api.requests,
        "get",
        lambda url, **kwargs: MockResponse(search_data),
    )

    result = api.search_anime("Naruto (no date)")

    assert result[0]["year"] is None


def test_get_anime_metadata_includes_year(monkeypatch: Any) -> None:
    from shownamer.providers import anime as anime_provider

    monkeypatch.setattr(anime_provider, "_anime_cache", {})

    monkeypatch.setattr(
        anime_provider,
        "search_anime",
        lambda query: [
            {
                "id": "1",
                "title": "Naruto",
                "titles": {"en": "Naruto"},
                "type": "TV",
                "episodes": 220,
                "year": "2002",
            }
        ],
    )

    monkeypatch.setattr(
        anime_provider,
        "get_anime_episode",
        lambda anime_id, number: {
            "number": 1,
            "title": "Enter: The Land of Waves!",
        },
    )

    assert anime_provider.get_anime_metadata("Naruto", 1) == {
        "title": "Naruto",
        "year": "2002",
        "episode": 1,
        "episode_title": "Enter: The Land of Waves!",
    }


def test_omdb_metadata(monkeypatch: Any) -> None:
    movie_data = load_fixture("omdb_movie.json")
    calls: list[tuple[str, dict[str, Any]]] = []

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        calls.append((url, kwargs))
        return MockResponse(movie_data)

    monkeypatch.setattr(api.requests, "get", mock_get)

    result = api.fetch_omdb_metadata(
        "Inception",
        year="2010",
        api_key="test-key",
    )

    assert result is not None
    assert result["Source"] == "omdb"
    assert result["Title"] == "Inception"

    assert len(calls) == 1
    assert calls[0][0] == api.OMDB_URL
    assert calls[0][1]["params"] == {
        "t": "Inception",
        "apikey": "test-key",
        "type": "movie",
        "y": "2010",
    }
    assert calls[0][1]["timeout"] == 8


def test_omdb_metadata_by_imdb_id(monkeypatch: Any) -> None:
    movie_data = load_fixture("omdb_movie.json")
    calls: list[tuple[str, dict[str, Any]]] = []

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        calls.append((url, kwargs))
        return MockResponse(movie_data)

    monkeypatch.setattr(api.requests, "get", mock_get)

    result = api.fetch_omdb_metadata_by_imdb_id(
        "tt1375666",
        api_key="test-key",
    )

    assert result is not None
    assert result["Title"] == "Inception"
    assert "Source" not in result

    assert len(calls) == 1
    assert calls[0][0] == api.OMDB_URL
    assert calls[0][1]["params"] == {
        "i": "tt1375666",
        "apikey": "test-key",
    }
    assert calls[0][1]["timeout"] == 8


def test_omdb_metadata_not_found(monkeypatch: Any) -> None:
    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        return MockResponse(
            {
                "Response": "False",
                "Error": "Movie not found!",
            }
        )

    monkeypatch.setattr(api.requests, "get", mock_get)

    result = api.fetch_omdb_metadata(
        "Unknown Movie",
        api_key="test-key",
    )

    assert result is None
