# scan.py - discover media files in a directory

from __future__ import annotations

import os


def scan_directory(directory: str, extensions: list[str]) -> list[str]:
    allowed_extensions = {extension.lower() for extension in extensions}

    with os.scandir(directory) as entries:
        return [
            entry.name
            for entry in entries
            if os.path.splitext(entry.name)[1][1:].lower() in allowed_extensions
            and entry.is_file()
        ]
