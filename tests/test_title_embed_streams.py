"""ffmpeg title embedding keeps every stream and attachment."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from shownamer import titleEmbed

needs_ffmpeg = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg and ffprobe are required",
)


def test_ffmpeg_command_maps_every_stream(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    media = tmp_path / "a.mkv"
    media.write_text("old")
    commands: list[list[str]] = []

    def run(command: list[str], **kwargs: Any) -> Any:
        commands.append(command)
        Path(command[-1]).write_text("new")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(titleEmbed.subprocess, "run", run)

    assert titleEmbed._embedViaffmpeg(media, "Title") is True
    assert commands[0][commands[0].index("-map") + 1] == "0"


def make_media(directory: Path) -> Path:
    (directory / "one.srt").write_text("1\n00:00:00,000 --> 00:00:00,500\nOne\n")
    (directory / "two.srt").write_text("1\n00:00:00,000 --> 00:00:00,500\nTwo\n")
    (directory / "font.ttf").write_bytes(b"not a real font")

    media = directory / "multi.mkv"

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=1:size=64x64:rate=5",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=880:duration=1",
            "-i",
            str(directory / "one.srt"),
            "-i",
            str(directory / "two.srt"),
            "-map",
            "0",
            "-map",
            "1",
            "-map",
            "2",
            "-map",
            "3",
            "-map",
            "4",
            "-c:v",
            "mpeg4",
            "-c:a",
            "aac",
            "-c:s",
            "srt",
            "-attach",
            str(directory / "font.ttf"),
            "-metadata:s:t:0",
            "mimetype=application/x-truetype-font",
            str(media),
        ],
        check=True,
    )

    return media


def probe(path: Path) -> tuple[list[str], str | None]:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type:format_tags=title",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    data = json.loads(result.stdout)
    kinds = sorted(stream["codec_type"] for stream in data["streams"])

    return kinds, data.get("format", {}).get("tags", {}).get("title")


@needs_ffmpeg
def test_embed_keeps_every_stream_and_attachment(tmp_path: Path) -> None:
    media = make_media(tmp_path)
    kinds_before, _ = probe(media)

    assert kinds_before == [
        "attachment",
        "audio",
        "audio",
        "subtitle",
        "subtitle",
        "video",
    ]

    assert titleEmbed._embedViaffmpeg(media, "New Title") is True

    kinds_after, title = probe(media)

    assert kinds_after == kinds_before
    assert title == "New Title"
