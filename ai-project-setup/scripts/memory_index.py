#!/usr/bin/env python3
"""Build a disposable, local task lookup for large project histories."""

import argparse
import hashlib
import json
from pathlib import Path
import stat
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import decisions
from portable import configure_output, linked
import task_records
import verification


def outside(root, path):
    if not path.is_absolute() or path.resolve().is_relative_to(root) or linked(path):
        raise ValueError("use an absolute, private index path outside the project")
    task_records.check_directory(path.parent)


def windows_change_time(path):
    """Use NT change time. Python's Windows st_ctime represents creation."""
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    create.restype = wintypes.HANDLE
    # Metadata-only handle, all sharing, OPEN_EXISTING, OPEN_REPARSE_POINT.
    handle = create(str(path), 0x80, 7, None, 3, 0x00200000, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        # FILE_BASIC_INFO begins with four signed 64-bit timestamps.
        basic = (ctypes.c_longlong * 5)()
        get_info = kernel.GetFileInformationByHandleEx
        get_info.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
        if not get_info(handle, 0, ctypes.byref(basic), ctypes.sizeof(basic)):
            raise ctypes.WinError(ctypes.get_last_error())
        return basic[3]
    finally:
        kernel.CloseHandle(wintypes.HANDLE(handle))


def stamp(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or getattr(info, "st_reparse_tag", 0):
        raise ValueError("cannot index linked or non-file records")
    changed = windows_change_time(path) if sys.platform == "win32" else info.st_ctime_ns
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, changed


def inventory(root):
    """Check all routing files without reading the contents of unrelated records."""
    fingerprint = hashlib.sha256(str(root).encode("utf-8"))
    directory = decisions.decision_directory(root)
    if directory:
        for folder in (directory, directory / "retirements"):
            names = decisions.retirement_names(folder)
            for key in sorted(names):
                path = task_records.record_path(folder, key, names)
                fingerprint.update(repr((folder.name, key, stamp(path))).encode())
    runs = verification.record_dir(root)
    for key in verification.records(runs):
        task_records.check_directory(runs / key)
        fingerprint.update(repr((key, stamp(runs / key / "start.json"))).encode())
    return fingerprint.hexdigest()


def checksum(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def build(root, path):
    root = verification.root_path(root)
    outside(root, path)
    before = inventory(root)
    routes = {"decisions": {}, "runs": {}}
    for record in decisions.list_decisions(root, history=True):
        routes["decisions"][record["id"]] = record["tasks"]
    directory = verification.record_dir(root)
    for key in verification.records(directory):
        routes["runs"][key] = [verification.read_start(directory / key)["task"]]
    if before != inventory(root):
        raise ValueError("records changed while indexing, retry after writers finish")
    payload = {"schema": 1, "inventory": before, "routes": routes}
    data = json.dumps({"data": payload, "checksum": checksum(payload)}, sort_keys=True)
    task_records.write_record(path, (data + "\n").encode())


class Scan:
    """Track logical decision and run reads. A cache miss always scans source records."""

    def __init__(self, root, path=None):
        self.routes = None
        self.stats = dict(index="unused", available=0, read=0, relevant=0, inactive_decisions=0)
        if path is None:
            return
        outside(root, path)
        self.stats["index"] = "stale"
        try:
            document = json.loads(task_records.read_record(path)[0])
            data = document["data"]
            if (data["schema"] != 1 or checksum(data) != document["checksum"]
                    or data["inventory"] != inventory(root)):
                return
            routes = data["routes"]
            for kind in ("decisions", "runs"):
                if not isinstance(routes[kind], dict) or not all(
                        isinstance(group, list) and group and all(isinstance(t, str) for t in group)
                        for group in routes[kind].values()):
                    return
            self.routes = routes
            self.stats["index"] = "used"
        except (OSError, ValueError, KeyError, TypeError):
            return

    def select(self, kind, names, task):
        self.stats["available"] += len(names)
        if self.routes is not None:
            routes = self.routes[kind]
            if routes.keys() != set(names):
                raise ValueError("records changed during selection, retry without --index")
            names = [name for name in names if task in routes[name]]
        self.stats["read"] += len(names)
        return names


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path)
    parser.add_argument("path", type=Path, help="new absolute file outside the project")
    args = parser.parse_args()
    try:
        build(args.root, args.path)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
