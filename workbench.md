# Shownamer workbench

## Status

- Stage: 1.0 (planning)
- Version: 2.5.1
- Next action: P0 (characterization tests)

## Compatibility contract (frozen until stage 3)

- All CLI flags, defaults and semantics unchanged. New flags/aliases only.
- Default formats unchanged:
  - show `{name} S{season:02}E{episode:02} - {title}`
  - movie `{name} ({year})`
  - anime `{title} - {episode:02}. {episode_title}`
- Anime `{title}` stays the series title (it means the episode title in show mode; fix in 3.0).
- Console line shapes unchanged (`[rename] 'a' → 'b'`, `[skip] ...`).
- Key files unchanged: `~/.shownamer_omdb_key`, `~/.shownamer_tmdb_key`.
- Exit code stays 0 (change in 3.0).
- `--title` string shapes unchanged (including `S02xE12`).
- Python floor stays >=3.7 until decided (see Decisions).

## Findings

Evidence: R = read in code, X = executed offline.

### A. Mode inconsistency (stage 1.1)

| ID  | Finding                                                                                     | Evidence             |
| --- | ------------------------------------------------------------------------------------------- | -------------------- |
| A1  | Anime branch in `process_file` returns early: `--title` never runs                          | R core.py:185-250    |
| A2  | `--name` ignores `--anime`; `list_detected_media` uses the show parser                      | R core.py:41-43, 562 |
| A3  | Anime `--format` keys differ from show keys: `{name}`, `{season}`, `{year}` raise KeyError  | R core.py:202-219    |
| A4  | `--movie` and `--anime` are not exclusive; anime silently wins                              | R **main**.py        |
| A5  | Only anime is threaded. Shows and movies run sequentially                                   | R core.py:51-62      |
| A6  | Anime ignores the season in the filename (`S02E05` becomes episode 5 of the season-1 entry) | R utils.py:121-145   |
| A7  | Anime accepts only Kitsu subtype `tv`; ONA/OVA/special never match                          | R core.py:925        |

### B. Performance (stage 1.1)

| ID  | Finding                                                                                            | Fix                                                                    |
| --- | -------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| B1  | Show mode: 2 requests per file (search + episodebynumber), no caching. 100 episodes = 200 requests | 1 search + 1 episode list per distinct show; local dict lookup         |
| B2  | TVmaze calls have no timeout and no shared Session                                                 | one `requests.Session`, timeout everywhere                             |
| B3  | Anime: 1 request per episode                                                                       | page the episode list (20 per page), sparse fields, cache per anime id |
| B4  | `titleEmbed` ffmpeg remuxes the whole file per video (GBs of I/O)                                  | mkv: `mkvpropedit` in place; mp4: mutagen; ffmpeg only as fallback     |
| B5  | Regexes compiled inside functions; 16 `re.sub` per filename for tags                               | module-level compiled single alternation                               |
| B6  | `[e.lower() for e in args.ext]` rebuilt per file                                                   | frozenset once; `os.scandir` + `is_file`                               |
| B7  | `validate_format` runs per file                                                                    | validate once at startup                                               |
| B8  | No retry or 429 handling; TVmaze documents a per-IP rate limit (verify)                            | token bucket + backoff on 429                                          |
| B9  | Movie `--name` is sequential and re-resolves per distinct name                                     | resolve distinct names in parallel                                     |

### C. Correctness and safety (fix in 1.x if flagged "now")

| ID  | Finding                                                                                                                 | Now?                   |
| --- | ----------------------------------------------------------------------------------------------------------------------- | ---------------------- |
| C1  | ffmpeg embed uses `-codec copy` without `-map 0`: drops extra audio/subtitle tracks and mkv attachments (fonts)         | now (data loss)        |
| C2  | Embed does `unlink()` then `rename()`: file lost if rename fails                                                        | now                    |
| C3  | Rename uses `exists()` then `move()`; races under threads; `shutil.move` overwrites on POSIX                            | now                    |
| C4  | No collision detection between two files mapping to the same target                                                     | now                    |
| C5  | Case-insensitive filesystems: case-only renames are skipped as "exists"                                                 | now                    |
| C6  | API keys sent over `http://` (OMDb, TVmaze)                                                                             | now                    |
| C7  | Key files written world-readable                                                                                        | now                    |
| C8  | `--api-key` only still prompts for a TMDb key (`args.tmdb_api_key or get_tmdb_key()`)                                   | now                    |
| C9  | `input()` prompts inside resolution; unsafe once threaded                                                               | now (hoist to startup) |
| C10 | Nonexistent `--dir` gives a traceback; directories named `x.mkv` are treated as files                                   | now                    |
| C11 | `S01E105` parses as episode 10 (`\d{1,2}` with no boundary)                                                             | 2.0                    |
| C12 | Movie year picks the first match: `Blade.Runner.2049.2017` gives 2049; `2001.A.Space.Odyssey.1968` gives empty name (X) | 2.0                    |
| C13 | Stray `(` left in movie name: `Movie 300 (2006)` gives `Movie 300 (` (X)                                                | 2.0                    |
| C14 | `capitalize()` lowercases acronyms (`Us`, `Tv`)                                                                         | 2.0                    |
| C15 | `Dr. Stone` becomes `Dr  Stone` (double space) (X)                                                                      | 2.0                    |
| C16 | TVmaze search takes result 0 with no scoring                                                                            | 2.0                    |
| C17 | `--ext .mkv` (leading dot) matches nothing                                                                              | 2.0                    |
| C18 | Trailing dots/spaces not stripped for Windows names                                                                     | 2.0                    |

### D. Structure (stage 1.2)

- D1: `core.py` mixes parsing, resolving, planning, printing, renaming and embedding. The 130-line `.get("X","N/A")` block in `list_detected_media` should be table-driven.
- D2: Mixed absolute and relative imports. Cache ownership split between `core._anime_cache` and `api._anime_*_cache`.
- D3: `tomli` and `importlib-metadata` are declared but unused. Version duplicated in `pyproject.toml` and `__init__.py`.
- D4: `main()` has no `argv` param; `RenameArgs` protocol types `name` as `str | None` but it is a bool flag.
- D5: Tests are one bash script using the live network, and it skips on failure.

## Target architecture

One pipeline for every mode. A mode only supplies a parser, a provider and a default format.

```text
scan -> parse -> group -> resolve -> plan -> execute -> report
```

- scan: `os.scandir`, ext frozenset, files only, sorted (deterministic output)
- parse: pure functions, compiled regexes, no I/O
- group: by (mode, normalized query), so one lookup per show/anime/movie
- resolve: parallel across groups, shared Session, rate limiter, in-memory cache
- plan: pure; builds `src -> dst`, detects collisions and case-only renames
- execute: serial renames (atomic `os.replace`), then parallel title embeds
- report: the only place that prints; `--dry-run` stops before execute

Proposed modules: `cli.py`, `model.py`, `scan.py`, `parsing/{show,movie,anime}.py`, `providers/{tvmaze,kitsu,tmdb,omdb}.py`, `planner.py`, `executor.py`, `embed.py`, `report.py`. Keep `__main__.py` and `titleEmbed` as thin shims.

```python
from dataclasses import dataclass
from typing import Protocol

@dataclass(frozen=True)  # add slots=True once floor is >=3.10
class Parsed:
    path: str
    kind: str  # "show" | "movie" | "anime"
    query: str
    season: int | None = None
    episode: int | None = None
    year: str | None = None

class Provider(Protocol):
    def resolve(self, group: list[Parsed]) -> dict[str, dict]: ...
```

## Work plan

- [ ] P0 safety net
  - [ ] pytest characterization tests for parsers (golden input/output from current behavior, bugs included, marked `xfail(strict)` where they are 2.0 items)
  - [ ] recorded API fixtures (no live network)
  - [ ] golden CLI output per mode for dry-run, `--name`, `--title`, `--format`
  - [ ] keep `tests/cli-test` as a live smoke test
  - Done when: suite passes on the untouched 2.5.1 code
- [ ] P1 structure (1.2)
  - [ ] split modules per above; move logic, change nothing
  - [ ] single-source version, drop unused deps, consistent imports, `main(argv)`
  - Done when: P0 suite still green, no golden diff
- [ ] P2 unify modes (1.1)
  - [ ] one pipeline; delete the anime early return (A1-A4)
  - [ ] `{name}`/`{season}`/`{year}` added as anime aliases (additive)
  - [ ] reject `--movie --anime` together
  - Done when: `--title`, `--name`, `--format`, `--dry-run` work identically in all modes
- [ ] P3 speed (1.1)
  - [ ] B1-B3, B5-B9 (grouping, episode lists, Session, limiter, scandir)
  - [ ] threads for all modes; keys and prompts resolved once at startup (C9)
  - Done when: request counts and wall time per mode beat 2.5.1 on a 100-file fixture dir; anime is not slower
- [ ] P4 safety (1.1)
  - [ ] C1-C10 (planner collisions, atomic replace, embed fix, https, key perms, key prompt logic, dir validation)
  - [ ] embed backends per B4
- [ ] P5 close-out
  - [ ] README/CONTRIBUTING touch-ups, changelog, version decision
  - [ ] user sign-off, then open 2.0 with C11-C18

## Decisions needed

1. Python floor: keep >=3.7 (no `slots=True`, no `match`) or bump (3.9 or 3.10) as a packaging change.
2. Are C1-C10 in 1.x as above, or all deferred to 2.0?
3. Concurrency model: threads + `requests` (recommended, no new deps) vs `asyncio` + `httpx`.
4. Adding optional `mkvpropedit` as an external tool for fast mkv embedding (falls back to ffmpeg).

## Log

- 2026-11-24: evaluation done, plan drafted, no code changed.

## Decisions (revised 2026-11-24)

4. Embed tiers: mutagen (mp4/m4v/mov) -> mkvpropedit (mkv/webm, optional, detected once at startup) -> ffmpeg fallback.
   - Built-in EBML patcher dropped from stage 1. Revisit in 3.0 only if zero-install speed is wanted.
   - Verbose-only hint to install mkvtoolnix when mkv hits the ffmpeg path.
   - Skip-equal only for mp4.

## Log

- 2026-11-24: decision 4 revised (mkvpropedit in, EBML patcher out). P0 next.
- 2026-11-24: findings verified offline, E1-E6 added, issues mapped (#10,#6,#7 -> P2/P3; #4 -> 2.0; #5 -> 3.0). P0 step 1 (parser tests) done. Next: recorded API fixtures and golden CLI output.
