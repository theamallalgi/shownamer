"""Deterministic API tests using local response fixtures."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
import requests
from requests.adapters import HTTPAdapter

from shownamer import api
from shownamer.providers import kitsu, omdb, tmdb, tvmaze

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> Any:
    with (FIXTURES / name).open(encoding="utf-8") as file:
        return json.load(file)


class MockResponse:
    def __init__(self, data: Any, status_code: int = 200) -> None:
        self.data = data
        self.status_code = status_code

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

    monkeypatch.setattr(tmdb._session, "get", mock_get)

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


def test_tmdb_enriches_ratings_and_awards_from_omdb(monkeypatch: Any) -> None:
    search_data = load_fixture("tmdb_search.json")
    movie_data = load_fixture("tmdb_movie.json")
    omdb_requests: list[dict[str, Any]] = []

    def tmdb_get(url: str, **kwargs: Any) -> MockResponse:
        if url.endswith("/search/movie"):
            return MockResponse(search_data)

        return MockResponse(movie_data)

    def omdb_get(url: str, **kwargs: Any) -> MockResponse:
        omdb_requests.append(kwargs["params"])

        return MockResponse(
            {
                "Response": "True",
                "Ratings": [{"Source": "Rotten Tomatoes", "Value": "87%"}],
                "Awards": "Won 4 Oscars.",
            }
        )

    monkeypatch.setattr(tmdb._session, "get", tmdb_get)
    monkeypatch.setattr(omdb._session, "get", omdb_get)

    result = api.fetch_tmdb_metadata(
        "Inception",
        year="2010",
        api_key="tmdb-key",
        omdb_api_key="omdb-key",
    )

    assert result is not None
    assert result["Ratings"] == [{"Source": "Rotten Tomatoes", "Value": "87%"}]
    assert result["Awards"] == "Won 4 Oscars."
    assert omdb_requests == [{"i": "tt1375666", "apikey": "omdb-key"}]


def test_tmdb_no_search_results(monkeypatch: Any) -> None:
    calls = 0

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        nonlocal calls
        calls += 1
        return MockResponse({"results": []})

    monkeypatch.setattr(tmdb._session, "get", mock_get)

    result = api.fetch_tmdb_metadata("Unknown Movie", api_key="test-key")

    assert result is None
    assert calls == 1


@pytest.mark.parametrize("status", [401, 404, 429, 500])
def test_tmdb_search_http_error_is_a_failure_not_no_match(
    monkeypatch: Any,
    capsys: Any,
    status: int,
) -> None:
    calls = 0

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        nonlocal calls
        calls += 1
        return MockResponse({"status_code": 25, "status_message": "x"}, status)

    monkeypatch.setattr(tmdb._session, "get", mock_get)

    assert api.fetch_tmdb_metadata("Inception", api_key="test-key") is None

    assert calls == 1

    # INFO: the exact line also proves the api_key is not printed.
    assert capsys.readouterr().out == f"[!] TMDb request failed: HTTP {status}\n"


def test_tmdb_details_http_error_is_reported(
    monkeypatch: Any,
    capsys: Any,
) -> None:
    search_data = load_fixture("tmdb_search.json")

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        if url.endswith("/search/movie"):
            return MockResponse(search_data)

        return MockResponse({"status_code": 25}, 429)

    monkeypatch.setattr(tmdb._session, "get", mock_get)

    assert api.fetch_tmdb_metadata("Inception", api_key="test-key") is None

    assert capsys.readouterr().out == "[!] TMDb request failed: HTTP 429\n"


@pytest.fixture
def tmdb_server(
    monkeypatch: Any,
) -> Iterator[Callable[[list[int]], list[str]]]:
    # INFO: a real loopback server, because mocking Session.get would skip the
    # adapter that does the retrying. The copy of the policy has no backoff,
    # and NO_PROXY keeps proxy settings away from 127.0.0.1.
    adapter = HTTPAdapter(max_retries=tmdb.RETRY.new(backoff_factor=0))
    monkeypatch.setitem(tmdb._session.adapters, "http://", adapter)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")

    search_data = load_fixture("tmdb_search.json")
    movie_data = load_fixture("tmdb_movie.json")
    servers: list[ThreadingHTTPServer] = []

    def start(statuses: list[int]) -> list[str]:
        hits: list[str] = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                # INFO: the last status repeats once the list runs out.
                status = statuses[min(len(hits), len(statuses) - 1)]
                hits.append(self.path)

                if status >= 400:
                    body: Any = {"status_code": 25, "status_message": "x"}
                elif self.path.startswith("/search/movie"):
                    body = search_data
                else:
                    body = movie_data

                payload = json.dumps(body).encode()

                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, format: str, *args: Any) -> None:
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(
            target=server.serve_forever,
            kwargs={"poll_interval": 0.01},
            daemon=True,
        ).start()
        servers.append(server)

        monkeypatch.setattr(
            tmdb,
            "TMDB_URL",
            f"http://127.0.0.1:{server.server_port}",
        )

        return hits

    yield start

    for server in servers:
        server.shutdown()
        server.server_close()


def test_tmdb_retry_policy() -> None:
    retry = tmdb.RETRY

    assert retry.total == 3
    assert retry.connect == 0
    assert retry.read == 0
    assert retry.backoff_factor == 0.5
    assert retry.retry_after_max == 10
    assert retry.respect_retry_after_header is True
    assert retry.raise_on_status is False
    assert set(retry.status_forcelist) == {429}

    adapter = tmdb._session.get_adapter("https://api.themoviedb.org/3/x")

    assert isinstance(adapter, HTTPAdapter)
    assert adapter.max_retries is retry


def test_tmdb_retries_429_then_succeeds(
    tmdb_server: Callable[[list[int]], list[str]],
) -> None:
    hits = tmdb_server([429, 200])

    result = api.fetch_tmdb_metadata("Inception", api_key="test-key")

    assert result is not None
    assert result["Title"] == "Inception"

    # INFO: the search (429, then 200) and the details request.
    assert len(hits) == 3


def test_tmdb_gives_up_after_three_retries(
    tmdb_server: Callable[[list[int]], list[str]],
    capsys: Any,
) -> None:
    hits = tmdb_server([429])

    assert api.fetch_tmdb_metadata("Inception", api_key="test-key") is None

    assert len(hits) == 4
    assert capsys.readouterr().out == "[!] TMDb request failed: HTTP 429\n"


@pytest.mark.parametrize("status", [401, 404, 500])
def test_tmdb_does_not_retry_other_errors(
    tmdb_server: Callable[[list[int]], list[str]],
    capsys: Any,
    status: int,
) -> None:
    hits = tmdb_server([status])

    assert api.fetch_tmdb_metadata("Inception", api_key="test-key") is None

    assert len(hits) == 1
    assert capsys.readouterr().out == f"[!] TMDb request failed: HTTP {status}\n"


def test_tmdb_reuses_connections(monkeypatch: Any) -> None:
    # INFO: a loopback keep-alive server counts TCP connections. Mocking
    # Session.get would skip the connection pool this test is about.
    opened: list[int] = []
    payload = json.dumps({"results": []}).encode()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def setup(self) -> None:
            opened.append(1)
            super().setup()

        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format: str, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(
        target=server.serve_forever,
        kwargs={"poll_interval": 0.01},
        daemon=True,
    ).start()

    # INFO: keep proxy settings away from 127.0.0.1 without touching the session.
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setattr(tmdb, "TMDB_URL", f"http://127.0.0.1:{server.server_port}")

    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(
                pool.map(
                    partial(api.fetch_tmdb_metadata, api_key="k"),
                    [f"Movie {n}" for n in range(12)],
                )
            )
    finally:
        server.shutdown()
        server.server_close()

    assert results == [None] * 12

    # INFO: at most one connection per worker; one per request would be 12.
    assert len(opened) <= 4


def test_kitsu_reuses_connections(monkeypatch: Any) -> None:
    # INFO: a loopback keep-alive server counts TCP connections. Mocking
    # Session.get would skip the connection pool this test is about.
    opened: list[int] = []
    payload = json.dumps({"data": []}).encode()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def setup(self) -> None:
            opened.append(1)
            super().setup()

        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format: str, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(
        target=server.serve_forever,
        kwargs={"poll_interval": 0.01},
        daemon=True,
    ).start()

    # INFO: keep proxy settings away from 127.0.0.1 without touching the session.
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setattr(kitsu, "KITSU_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setattr(kitsu, "_anime_episode_cache", {})

    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(
                pool.map(
                    partial(api.get_anime_episode, "1"),
                    range(1, 13),
                )
            )
    finally:
        server.shutdown()
        server.server_close()

    assert results == [None] * 12

    # INFO: at most one connection per worker; one per request would be 12.
    assert len(opened) <= 4


def test_kitsu_concurrent_searches_share_one_request(monkeypatch: Any) -> None:
    search_data = load_fixture("kitsu_search.json")
    count = 0
    count_lock = threading.Lock()

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        nonlocal count

        # INFO: keeps the first request in flight while the other workers arrive.
        time.sleep(0.05)

        with count_lock:
            count += 1

        return MockResponse(search_data)

    # INFO: patch the cache in kitsu itself; the api facade attribute is a
    # different name and would not reset it.
    monkeypatch.setattr(kitsu, "_anime_search_cache", {})
    monkeypatch.setattr(kitsu._session, "get", mock_get)

    workers = 8
    barrier = threading.Barrier(workers)

    def lookup(_: int) -> list[dict[str, Any]]:
        barrier.wait(timeout=5)

        return api.search_anime("Naruto (stampede)")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(lookup, range(workers)))

    assert count == 1
    assert all(result == results[0] for result in results)
    assert results[0][0]["title"] == "Naruto"


def test_omdb_reuses_connections(monkeypatch: Any) -> None:
    # INFO: a loopback keep-alive server counts TCP connections. Mocking
    # Session.get would skip the connection pool this test is about.
    opened: list[int] = []
    payload = json.dumps({"Response": "False"}).encode()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def setup(self) -> None:
            opened.append(1)
            super().setup()

        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format: str, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(
        target=server.serve_forever,
        kwargs={"poll_interval": 0.01},
        daemon=True,
    ).start()

    # INFO: keep proxy settings away from 127.0.0.1 without touching the session.
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setattr(omdb, "OMDB_URL", f"http://127.0.0.1:{server.server_port}/")

    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(
                pool.map(
                    partial(api.fetch_omdb_metadata, api_key="k"),
                    [f"Movie {n}" for n in range(12)],
                )
            )
    finally:
        server.shutdown()
        server.server_close()

    assert results == [None] * 12

    # INFO: at most one connection per worker; one per request would be 12.
    assert len(opened) <= 4


@pytest.fixture
def tvmaze_state(monkeypatch: Any) -> None:
    # INFO: the TVMaze caches live at module level, so each test starts empty.
    monkeypatch.setattr(tvmaze, "_search_cache", {})
    monkeypatch.setattr(tvmaze, "_episode_cache", {})


def test_tvmaze_search(monkeypatch: Any, tvmaze_state: None) -> None:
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


def test_tvmaze_search_is_cached(monkeypatch: Any, tvmaze_state: None) -> None:
    responses: dict[str, Any] = {
        "Doctor Who": load_fixture("tvmaze_search.json"),
        "Unknown Show": [],
    }
    queries: list[str] = []

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        query = kwargs["params"]["q"]
        queries.append(query)
        return MockResponse(responses[query])

    monkeypatch.setattr(tvmaze._session, "get", mock_get)

    first = api.search_media("Doctor Who")

    assert first is not None
    assert api.search_media("Doctor Who") is first
    assert api.search_media("  doctor who ") is first
    assert queries == ["Doctor Who"]

    # INFO: "no results" is a real answer, so it is cached as well.
    assert api.search_media("Unknown Show") is None
    assert api.search_media("Unknown Show") is None
    assert queries == ["Doctor Who", "Unknown Show"]


def test_tvmaze_search_error_is_not_cached(
    monkeypatch: Any,
    tvmaze_state: None,
    capsys: Any,
) -> None:
    search_data = load_fixture("tvmaze_search.json")
    calls = 0

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        nonlocal calls
        calls += 1

        if calls == 1:
            raise requests.exceptions.ConnectionError("offline")

        return MockResponse(search_data)

    monkeypatch.setattr(tvmaze._session, "get", mock_get)

    assert api.search_media("Doctor Who") is None
    assert "[!] Error searching for Doctor Who: offline" in capsys.readouterr().out

    result = api.search_media("Doctor Who")

    assert result is not None
    assert result["id"] == 82
    assert calls == 2


def test_tvmaze_episode_lookup(monkeypatch: Any, tvmaze_state: None) -> None:
    episodes_data = load_fixture("tvmaze_episodes.json")
    calls: list[tuple[str, dict[str, Any]]] = []

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        calls.append((url, kwargs))
        return MockResponse(episodes_data)

    monkeypatch.setattr(tvmaze._session, "get", mock_get)

    result = api.get_episode_by_number("82", 1, 1)

    assert result is not None
    assert result["name"] == "Rose"
    assert result["season"] == 1
    assert result["number"] == 1

    assert len(calls) == 1
    assert calls[0][0] == f"{api.BASE_URL}/shows/82/episodes"
    assert calls[0][1]["timeout"] == (5, 10)


def test_tvmaze_episode_lookups_are_local(
    monkeypatch: Any,
    tvmaze_state: None,
) -> None:
    episodes_data = load_fixture("tvmaze_episodes.json")
    calls: list[str] = []

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        calls.append(url)
        return MockResponse(episodes_data)

    monkeypatch.setattr(tvmaze._session, "get", mock_get)

    second = api.get_episode_by_number("82", 1, 2)
    next_season = api.get_episode_by_number("82", 2, 1)
    missing = api.get_episode_by_number("82", 9, 9)
    # INFO: renamer.py passes the show id as an int; it must share the cache.
    by_int_id = api.get_episode_by_number(82, 1, 1)  # type: ignore[arg-type]

    assert second is not None
    assert second["name"] == "The End of the World"
    assert next_season is not None
    assert next_season["name"] == "New Earth"
    assert missing is None
    assert by_int_id is not None
    assert by_int_id["name"] == "Rose"

    assert calls == [f"{api.BASE_URL}/shows/82/episodes"]


def test_tvmaze_episode_list_error_is_not_cached(
    monkeypatch: Any,
    tvmaze_state: None,
    capsys: Any,
) -> None:
    episodes_data = load_fixture("tvmaze_episodes.json")
    calls = 0

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        nonlocal calls
        calls += 1

        if calls == 1:
            raise requests.exceptions.ConnectionError("offline")

        return MockResponse(episodes_data)

    monkeypatch.setattr(tvmaze._session, "get", mock_get)

    assert api.get_episode_by_number("82", 1, 1) is None
    assert (
        "[!] Error getting episode list for show 82: offline" in capsys.readouterr().out
    )

    result = api.get_episode_by_number("82", 1, 1)

    assert result is not None
    assert result["name"] == "Rose"
    assert calls == 2


def test_tvmaze_concurrent_lookups_share_requests(
    monkeypatch: Any,
    tvmaze_state: None,
) -> None:
    search_data = load_fixture("tvmaze_search.json")
    episodes_data = load_fixture("tvmaze_episodes.json")
    counts = {"search": 0, "episodes": 0}
    count_lock = threading.Lock()

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        # INFO: keeps the first request in flight while the other workers arrive.
        time.sleep(0.05)

        kind = "search" if "/search/" in url else "episodes"

        with count_lock:
            counts[kind] += 1

        return MockResponse(search_data if kind == "search" else episodes_data)

    monkeypatch.setattr(tvmaze._session, "get", mock_get)

    workers = 8
    barrier = threading.Barrier(workers)

    def lookup(_: int) -> tuple[Any, Any]:
        barrier.wait(timeout=5)

        return (
            api.search_media("Doctor Who"),
            api.get_episode_by_number("82", 1, 1),
        )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(lookup, range(workers)))

    assert counts == {"search": 1, "episodes": 1}

    for show, episode in results:
        assert show is not None
        assert show["id"] == 82
        assert episode is not None
        assert episode["name"] == "Rose"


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


@pytest.fixture
def tvmaze_server(
    monkeypatch: Any,
    tvmaze_state: None,
) -> Iterator[Callable[[list[int], Any], list[str]]]:
    # INFO: a real loopback server, because mocking Session.get would skip the
    # adapter that does the retrying. The copy of the policy has no backoff,
    # and trust_env=False keeps proxy settings away from 127.0.0.1.
    adapter = HTTPAdapter(max_retries=tvmaze.RETRY.new(backoff_factor=0))
    monkeypatch.setitem(tvmaze._session.adapters, "http://", adapter)
    monkeypatch.setattr(tvmaze._session, "trust_env", False)

    servers: list[ThreadingHTTPServer] = []

    def start(statuses: list[int], body: Any) -> list[str]:
        hits: list[str] = []
        payload = json.dumps(body).encode()

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                # INFO: the last status repeats once the list runs out.
                status = statuses[min(len(hits), len(statuses) - 1)]
                hits.append(self.path)

                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, format: str, *args: Any) -> None:
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(
            target=server.serve_forever,
            kwargs={"poll_interval": 0.01},
            daemon=True,
        ).start()
        servers.append(server)

        monkeypatch.setattr(
            tvmaze,
            "BASE_URL",
            f"http://127.0.0.1:{server.server_port}",
        )

        return hits

    yield start

    for server in servers:
        server.shutdown()
        server.server_close()


def test_tvmaze_retry_policy() -> None:
    retry = tvmaze.RETRY

    assert retry.total == 3
    assert retry.connect == 0
    assert retry.read == 0
    assert retry.backoff_factor == 2
    assert retry.retry_after_max == 10
    assert retry.respect_retry_after_header is True
    assert retry.raise_on_status is False
    assert set(retry.status_forcelist) == {429}

    for url in ("http://api.tvmaze.com/x", "https://api.tvmaze.com/x"):
        adapter = tvmaze._session.get_adapter(url)

        assert isinstance(adapter, HTTPAdapter)
        assert adapter.max_retries is retry


def test_tvmaze_retries_429_then_succeeds(
    tvmaze_server: Callable[[list[int], Any], list[str]],
) -> None:
    hits = tvmaze_server([429, 429, 200], load_fixture("tvmaze_search.json"))

    result = api.search_media("Doctor Who")

    assert result is not None
    assert result["id"] == 82
    assert len(hits) == 3


def test_tvmaze_gives_up_after_three_retries(
    tvmaze_server: Callable[[list[int], Any], list[str]],
    capsys: Any,
) -> None:
    hits = tvmaze_server([429], [])

    assert api.search_media("Doctor Who") is None

    assert len(hits) == 4
    assert "[!] Error searching for Doctor Who: 429 Client Error" in (
        capsys.readouterr().out
    )


@pytest.mark.parametrize("status", [404, 500])
def test_tvmaze_does_not_retry_other_errors(
    tvmaze_server: Callable[[list[int], Any], list[str]],
    capsys: Any,
    status: int,
) -> None:
    hits = tvmaze_server([status], [])

    assert api.search_media("Doctor Who") is None

    assert len(hits) == 1
    assert f"{status} " in capsys.readouterr().out


def test_kitsu_search_anime(monkeypatch: Any) -> None:
    search_data = load_fixture("kitsu_search.json")
    calls: list[tuple[str, dict[str, Any]]] = []

    monkeypatch.setattr(kitsu, "_anime_search_cache", {})

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        calls.append((url, kwargs))
        return MockResponse(search_data)

    monkeypatch.setattr(kitsu._session, "get", mock_get)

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

    monkeypatch.setattr(kitsu, "_anime_episode_cache", {})

    def mock_get(url: str, **kwargs: Any) -> MockResponse:
        calls.append((url, kwargs))
        return MockResponse(episode_data)

    monkeypatch.setattr(kitsu._session, "get", mock_get)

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
        kitsu._session,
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

    monkeypatch.setattr(omdb._session, "get", mock_get)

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

    monkeypatch.setattr(omdb._session, "get", mock_get)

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

    monkeypatch.setattr(omdb._session, "get", mock_get)

    result = api.fetch_omdb_metadata(
        "Unknown Movie",
        api_key="test-key",
    )

    assert result is None


@pytest.mark.parametrize(
    "url",
    [api.BASE_URL, api.KITSU_URL, api.OMDB_URL, api.TMDB_URL],
    ids=["tvmaze", "kitsu", "omdb", "tmdb"],
)
def test_provider_urls_use_https(url: str) -> None:
    assert url.startswith("https://")


@pytest.mark.parametrize(
    "call",
    [
        lambda: api.fetch_omdb_metadata("Inception", api_key="SECRET-KEY"),
        lambda: api.fetch_omdb_metadata_by_imdb_id(
            "tt1375666",
            api_key="SECRET-KEY",
        ),
    ],
    ids=["by-title", "by-imdb-id"],
)
def test_omdb_failure_message_omits_url_and_key(
    monkeypatch: Any,
    capsys: Any,
    call: Callable[[], Any],
) -> None:
    def failing_get(url: str, **kwargs: Any) -> Any:
        raise requests.exceptions.ConnectionError(
            f"Max retries exceeded with url: /?apikey=SECRET-KEY ({url})"
        )

    monkeypatch.setattr(omdb._session, "get", failing_get)

    assert call() is None

    out = capsys.readouterr().out

    assert "SECRET-KEY" not in out
    assert out == "[!] OMDb lookup failed: ConnectionError\n"
