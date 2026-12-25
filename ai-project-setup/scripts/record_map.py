"""Read explicitly selected aliases for an established project's records."""

import csv
import io
import json
import re
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from discovery import project_root
from portable import linked

ROLES = {"instructions", "project", "tasks", "decisions", "verification", "handoff", "tools"}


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


def table(root, spec, focus, template):
    required = {"path", "task_id", "status"}
    if not required <= spec.keys() or spec.keys() - required - {"folder"}:
        raise ValueError("expected path, task_id, status and optional folder")
    columns = [scalar(spec[key]) for key in spec if key != "path"]
    if len(columns) != len(set(columns)) or any(spec[k] != spec[k].strip() for k in spec if k != "path"):
        raise ValueError("use distinct, trimmed column names")
    path = record(root, spec["path"], ".csv")
    with path.open("rb") as stream:
        raw = stream.read(4_194_305)
    if len(raw) > 4_194_304:
        raise ValueError("mapped CSV exceeds 4 MiB")
    rows = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    header = next(rows, [])
    if not all(header) or len(set(header)) != len(header) or not set(columns) <= set(header):
        raise ValueError("missing or duplicate CSV columns")
    query = scalar(focus).casefold() if focus is not None else None
    seen, exact, matches = set(), None, []
    for row in rows:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError("irregular CSV row")
        fields = dict(zip(header, row))
        key, status = scalar(fields[spec["task_id"]]), scalar(fields[spec["status"]])
        folded = key.casefold()
        if folded in seen:
            raise ValueError("duplicate task ID")
        seen.add(folded)
        folder = fields[spec["folder"]] if "folder" in spec else key
        if query and query in folded:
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
        try:
            result.update(table(root, spec, focus, template))
        except (csv.Error, UnicodeError):
            raise ValueError("invalid UTF-8 CSV data") from None
    elif focus is not None:
        raise ValueError("focused selection requires a CSV task map")
    return result
