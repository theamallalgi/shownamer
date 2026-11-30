# __main__.py - the cli stuff

from __future__ import annotations

import argparse
import os
from collections.abc import Iterable, Sequence
from typing import Any, cast

from . import __version__
from .core import process_directory
from .model import RenameArgs

# import sys


class _Fmt(argparse.RawTextHelpFormatter):
    def __init__(self, prog: str) -> None:
        super().__init__(prog, max_help_position=26, width=80)

    def _format_usage(
        self,
        usage: str | None,
        actions: Iterable[argparse.Action],
        groups: Iterable[Any],
        prefix: str | None,
    ) -> str:
        return (
            f"shownamer {__version__}\n"
            "Rename TV show and movie files using metadata from TVmaze, TMDb, "
            "and OMDb.\n"
            "\n"
            "Usage:\n"
            "  shownamer [options]\n"
            "\n"
        )

    def _format_action_invocation(self, action: argparse.Action) -> str:
        if not action.option_strings:
            (metavar,) = self._metavar_formatter(action, action.dest)(1)
            return metavar
        parts = list(action.option_strings)
        if action.nargs != 0:
            args_string = self._format_args(action, action.dest.upper())
            parts[-1] += " " + args_string
        return ", ".join(parts)

    def _format_actions_usage(
        self, actions: Iterable[argparse.Action], groups: Iterable[Any]
    ) -> str:
        return ""


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="shownamer",
        add_help=False,
        formatter_class=_Fmt,
    )

    g = parser.add_argument_group("Options")

    g.add_argument(
        "--dir",
        metavar="<path>",
        default=".",
        help="Directory to scan. Default: current directory.",
    )
    g.add_argument(
        "-m",
        "--movie",
        action="store_true",
        help="Target movie files instead of TV shows.",
    )
    g.add_argument(
        "--anime",
        action="store_true",
        help="Target anime files instead of TV shows.",
    )
    g.add_argument(
        "--api-key",
        metavar="<key>",
        help=(
            "OMDb API key. Overrides the stored key.\n"
            "  Giving either key skips the key prompts (stored keys still apply)."
        ),
    )
    g.add_argument(
        "--tmdb-api-key",
        metavar="<key>",
        help=(
            "TMDb API key. Overrides the stored key.\n"
            "  If configured, TMDb is used for movies instead of OMDb.\n"
            "  Falls back to OMDb automatically if TMDb has no match.\n"
            "  Giving either key skips the key prompts (stored keys still apply)."
        ),
    )
    g.add_argument(
        "--ext",
        metavar="<ext>",
        nargs="+",
        default=["mkv", "mp4", "avi", "mov", "flv"],
        help="File extensions to scan. Default: mkv mp4 avi mov flv.",
    )
    g.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without renaming any files.",
    )
    g.add_argument(
        "--verbose", action="store_true", help="Show detailed output during processing."
    )
    g.add_argument(
        "--name",
        action="store_true",
        help="List detected show or movie names in the directory.",
    )
    g.add_argument(
        "--format",
        metavar="<fmt>",
        help=(
            "Custom filename format string.\n"
            "  Show keys:     {name} {season} {episode} {title} {year}\n"
            "  Movie keys:    {name} {year} {director} {genre}\n"
            "  Anime keys:    {name} {season} {episode} {episode_title} {year}\n"
            "                 ({title} is an alias of {name})\n"
            "  Show default:  {name} S{season:02}E{episode:02} - {title}\n"
            "  Movie default: {name} ({year})\n"
            "  Anime default: {title} - {episode:02}. {episode_title}"
        ),
    )
    g.add_argument(
        "--char",
        metavar="<char>",
        default="",
        help="Replace illegal filename characters. Accepts: _ - . or empty.",
    )
    g.add_argument(
        "--title",
        action="store_true",
        help=(
            "Embed media title into file metadata after renaming.\n"
            "  Show: S02xE12 - Title  |  Movie: Name (Year)  |  "
            "Anime: S01xE05 - Title\n"
            "  Compatible with --format, --movie and --anime."
        ),
    )
    g.add_argument("-h", "--help", action="help", help="Print this help message.")
    g.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
        help="Print version and exit.",
    )

    args = parser.parse_args(argv)

    if args.movie and args.anime:
        parser.error("--movie and --anime cannot be used together")

    if not os.path.isdir(args.dir):
        parser.exit(1, f"[!] Not a directory: {args.dir}\n")

    # INFO: listing needs the read bit and stat-ing entries needs the execute
    # bit. The write bit is not checked: --dry-run and --name never write, and
    # a failed rename is reported per file.
    if not os.access(args.dir, os.R_OK | os.X_OK):
        parser.exit(1, f"[!] Cannot read directory: {args.dir}\n")

    process_directory(cast(RenameArgs, args))


if __name__ == "__main__":
    main()
