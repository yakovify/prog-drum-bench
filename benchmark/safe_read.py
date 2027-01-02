"""Read files that someone else wrote: answers from a coding agent, run folders from a contributor.

Opening a symbolic link gives the content of the file it points to, which can be any file on this computer.
What is read here ends up in results/ and on the website, so links are refused instead of followed.
"""
from __future__ import annotations

import os
import stat
from pathlib import Path


class UnsafeFile(ValueError):
    """The path is a symbolic link, or not a regular file."""


def check_regular_file(path: Path) -> None:
    """Raise UnsafeFile when `path` exists but is a link, a folder, a pipe or a device."""
    try:
        mode = path.lstat().st_mode  # lstat looks at the link itself, not at what it points to
    except FileNotFoundError:
        return
    if stat.S_ISLNK(mode):
        raise UnsafeFile(f"{path} is a symbolic link, which is not allowed here")
    if not stat.S_ISREG(mode):
        raise UnsafeFile(f"{path} is not a regular file")


def read_bytes(path: Path) -> bytes:
    """The content of a regular file. Raises UnsafeFile for anything else, FileNotFoundError when it is missing."""
    check_regular_file(path)
    # O_NOFOLLOW also refuses a link that is put in place after the check (Windows has no such flag).
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0))
    with open(descriptor, "rb") as file:
        return file.read()


def read_text(path: Path) -> str:
    return read_bytes(path).decode("utf-8")
