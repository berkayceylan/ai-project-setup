"""Shared filesystem and output conventions for the skill's command-line helpers."""

import stat
import sys


def linked(path):
    """Recognize symbolic links and Windows junctions, including on Python 3.9."""
    try:
        info = path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return False
    return (stat.S_ISLNK(info.st_mode) or
            getattr(info, "st_reparse_tag", 0) == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", -1))


def configure_output():
    """Preserve UTF-8 in pipes and escape unrepresentable characters on legacy consoles."""
    stream = sys.stdout
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding=stream.encoding if stream.isatty() else "utf-8",
                           errors="backslashreplace")
