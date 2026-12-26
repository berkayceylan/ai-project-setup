"""Read explicitly selected aliases for an established project's records."""

from contextlib import contextmanager
import csv
import io
import json
import os
import re
import stat
import sys
from threading import Lock

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from discovery import project_root
from portable import linked

ROLES = {"instructions", "project", "tasks", "decisions", "verification", "handoff", "tools"}
DEFAULT_CSV_BYTES = 64 * 1024 * 1024
MAX_CSV_RECORD_CHARS = 1024 * 1024
FIELD_LIMIT_LOCK = Lock()


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key in private JSON")
    return result


def read_private(root, path):
    if (not path.is_absolute() or linked(path) or not path.is_file()
            or path.resolve(strict=True).is_relative_to(root)):
        raise ValueError("select an absolute, regular JSON file outside the project")
    with path.open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError("private JSON exceeds 64 KiB")
    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise ValueError("invalid or duplicate private JSON fields") from None
    if not isinstance(data, dict) or not data:
        raise ValueError("expected a non-empty JSON object")
    return data


def portable_part(part):
    if (not part or part in (".", "..") or part.endswith((" ", "."))
            or re.search(r'[\\/:*?"<>|\[\]\x00-\x1f]', part)
            or re.fullmatch(r"(?:CON|CONIN\$|CONOUT\$|PRN|AUX|NUL|(?:COM|LPT)[1-9¹²³])", part.split(".")[0].rstrip(), re.I)):
        raise ValueError("unsafe record path component")


def record(root, name, suffix=".md", pattern=False):
    if not isinstance(name, str) or not name.lower().endswith(suffix):
        raise ValueError(f"expected a project-relative {suffix} path")
    path = root
    for part in name.split("/"):
        if pattern and part == "*":
            if not path.is_dir():
                raise ValueError("missing verification directory")
            path = None
            continue
        portable_part(part)
        if path is not None:
            path /= part
            if linked(path):
                raise ValueError("linked record paths are unsupported")
    if path is not None and (not path.is_file() or not path.resolve().is_relative_to(root)):
        raise ValueError("missing or invalid mapped record")
    return path


def scalar(value):
    if (not isinstance(value, str) or not value.strip() or len(value) > 256
            or any(ord(char) < 32 for char in value)):
        raise ValueError("invalid mapped column, identifier or status")
    return value.strip()


class CSVBytes(io.RawIOBase):
    """Bound the bytes consumed even if the file grows during the read."""

    def __init__(self, stream, limit):
        self.stream = stream
        self.limit = limit
        self.remaining = limit

    def readable(self):
        return True

    def readinto(self, buffer):
        if self.remaining == 0:
            if self.stream.read(1):
                raise ValueError(f"mapped CSV exceeds {self.limit} bytes")
            return 0
        count = self.stream.readinto(memoryview(buffer)[:self.remaining])
        self.remaining -= count
        return count


@contextmanager
def open_csv(path, limit):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError("mapped CSV must be a regular file")
    flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(os.open(path, flags), "rb", buffering=0) as stream:
        opened = os.fstat(stream.fileno())
        if not os.path.samestat(before, opened):
            raise ValueError("mapped CSV changed while being opened")
        if opened.st_size > limit:
            raise ValueError(f"mapped CSV exceeds {limit} bytes")
        with io.TextIOWrapper(io.BufferedReader(CSVBytes(stream, limit)),
                              encoding="utf-8-sig", newline="") as text:
            yield text
            # Compare handle timestamps only to the same handle. Windows path
            # timestamps may use a different precision.
            after = os.fstat(stream.fileno())
            if (not os.path.samestat(opened, path.lstat()) or
                    (opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) !=
                    (after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
                raise ValueError("mapped CSV changed during reading, retry the lookup")


class CSVLines:
    """Limit physical lines and all the lines in a quoted CSV record."""

    def __init__(self, stream):
        self.stream = stream
        self.remaining = MAX_CSV_RECORD_CHARS

    def __iter__(self):
        return self

    def __next__(self):
        line = self.stream.readline(self.remaining + 1)
        if not line:
            raise StopIteration
        self.remaining -= len(line)
        if self.remaining < 0:
            raise ValueError(f"mapped CSV record exceeds {MAX_CSV_RECORD_CHARS} characters")
        return line


def csv_rows(stream):
    lines = CSVLines(stream)
    reader = csv.reader(lines, strict=True)
    while True:
        lines.remaining = MAX_CSV_RECORD_CHARS
        # csv exposes a process-wide field limit. Scope the change to one parsed
        # record and restore the caller's setting on any exit.
        with FIELD_LIMIT_LOCK:
            previous = csv.field_size_limit(MAX_CSV_RECORD_CHARS)
            try:
                row = next(reader)
            except StopIteration:
                return
            except csv.Error as error:
                raise ValueError(f"invalid mapped CSV format near line {reader.line_num}") from error
            except UnicodeDecodeError as error:
                raise ValueError("invalid UTF-8 encoding in mapped CSV") from error
            finally:
                csv.field_size_limit(previous)
        yield row


def table(root, spec, focus, template):
    required = {"path", "task_id", "status"}
    if not required <= spec.keys() or spec.keys() - required - {"folder", "max_bytes"}:
        raise ValueError("expected path, task_id, status and optional folder and max_bytes")
    names = [spec[key] for key in spec if key not in {"path", "max_bytes"}]
    columns = [scalar(name) for name in names]
    if len(columns) != len(set(columns)) or columns != names:
        raise ValueError("use distinct, trimmed column names")
    limit = spec.get("max_bytes", DEFAULT_CSV_BYTES)
    if type(limit) is not int or limit <= 0:
        raise ValueError("max_bytes must be a positive integer")
    path = record(root, spec["path"], ".csv")
    query = scalar(focus).casefold() if focus is not None else None
    seen, exact, matches = set(), None, []
    with open_csv(path, limit) as stream:
        rows = csv_rows(stream)
        header = next(rows, [])
        if not all(header) or len(set(header)) != len(header) or not set(columns) <= set(header):
            raise ValueError("missing or duplicate CSV columns")
        id_index = header.index(spec["task_id"])
        status_index = header.index(spec["status"])
        folder_index = header.index(spec["folder"]) if "folder" in spec else id_index
        for row in rows:
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError("irregular CSV row")
            key, status = scalar(row[id_index]), scalar(row[status_index])
            folded = key.casefold()
            if folded in seen:
                raise ValueError("duplicate task ID")
            seen.add(folded)
            if query and query in folded:
                folder = row[folder_index] if template else None
                if query == folded:
                    exact = (key, status, folder)
                elif len(matches) < 2:
                    matches.append((key, status, folder))
    result = {"task_count": len(seen)}
    if query:
        if not exact and len(matches) != 1:
            raise ValueError("missing or ambiguous task ID, use an exact ID")
        key, status, folder = exact or matches[0]
        task = {"id": key, "status": status}
        if template:
            portable_part(folder)
            name = template.replace("*", folder)
            record(root, name)
            task["verification"] = name
        result["task"] = task
    return result


def mapped(root, source, focus=None):
    root = project_root(root)
    config = read_private(root, source)
    if config.keys() - ROLES:
        raise ValueError("unknown record role")
    result = {"records": {}}
    spec = config.get("tasks")
    template = None
    for role, name in config.items():
        if role == "tasks" and isinstance(name, dict):
            result["records"][role] = name.get("path")
            continue
        pattern = role == "verification" and isinstance(name, str) and "*" in name
        if pattern:
            if name.split("/").count("*") != 1 or name.count("*") != 1 or not isinstance(spec, dict):
                raise ValueError("use one whole folder wildcard with a CSV task map")
            template = name
        record(root, name, pattern=pattern)
        result["records"][role] = name
    if isinstance(spec, dict):
        result.update(table(root, spec, focus, template))
    elif focus is not None:
        raise ValueError("focused selection requires a CSV task map")
    return result
