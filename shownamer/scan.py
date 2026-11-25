# scan.py - discover media files in a directory

from __future__ import annotations

import os


def scan_directory(directory: str, extensions: list[str]) -> list[str]:
    allowed_extensions = [extension.lower() for extension in extensions]

    return [
        filename
        for filename in os.listdir(directory)
        if os.path.splitext(filename)[1][1:].lower() in allowed_extensions
    ]
