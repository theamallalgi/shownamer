# Changelog

All notable changes to Shownamer are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Versions before 2.6.0 are listed on the
[releases page](https://github.com/theamallalgi/shownamer/releases).

## [Unreleased]

### Fixed

- A `--format` string with unbalanced braces, such as `{name`, prints
  `[!] Error: Invalid format string: ...` instead of a traceback.

## [2.6.0] - 2026-11-30

### Added

- Anime mode supports `--title` and the `--format` placeholders `{name}`,
  `{season}`, `{episode}`, `{episode_title}` and `{year}`. `{title}` stays an
  alias of `{name}`. (#12)
- `.mkv` and `.mka` titles are edited in place with `mkvpropedit` when it is
  installed, with `ffmpeg` as the fallback. (#16)
- `urllib3>=2.6.3` is a declared dependency. Older versions fail on import
  because the retry policy uses `Retry(retry_after_max=...)`.

### Changed

- Shows, movies and anime are looked up in parallel (4 workers). TVmaze
  results are cached per show, so a show costs one search and one episode list
  instead of two requests per file. Every provider reuses connections and has
  timeouts, and TVmaze and TMDb retry on HTTP 429. (#20)
- When several files would get the same name, the first in sorted order keeps
  it and the others are skipped with a message naming the winner. Existing
  files are never overwritten, and `--dry-run` reports the same result as a
  real run. (#14)
- Rename and title lines are printed in sorted filename order. With `--title`,
  all rename lines come before all title lines.
- `--dry-run` reports a target that already exists as a skip instead of a
  rename.
- `--verbose` skip lines now read `[skip] <Reason>: '<subject>'`.
- TMDb HTTP errors print `[!] TMDb request failed: HTTP <status>` instead of
  reading as "no match".
- The help for `--api-key` and `--tmdb-api-key` says that giving either key
  skips the key prompts.

### Fixed

- `--api-key` alone no longer prompts for a TMDb key, and movie keys are
  resolved once at startup. (#19)
- `--movie` together with `--anime` is rejected with a usage error. (#13)
- A missing or unreadable `--dir` prints a short error and exits with status 1
  instead of a traceback. Directories and broken symlinks whose names end in a
  scanned extension are no longer treated as media files. (#15)
- `--title` with `ffmpeg` keeps every audio, subtitle and video stream and all
  attachments. (#16)
- The `ffmpeg` title embed replaces the file atomically, so the original
  survives a failed swap. (#17)
- A failed title embed (non-UTF-8 tool output, a null byte in the title, a
  failed temp-file cleanup) no longer stops the run after the renames.

### Security

- OMDb and TVmaze requests use HTTPS. (#18)
- Key files are created with mode `0600`, and existing ones are tightened when
  read. (#18)
- OMDb failures print only the exception name, so the request URL and API key
  cannot leak. (#18)

[Unreleased]: https://github.com/theamallalgi/shownamer/compare/v2.6.0...HEAD
[2.6.0]: https://github.com/theamallalgi/shownamer/releases/tag/v2.6.0
