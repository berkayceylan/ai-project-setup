#!/usr/bin/env python3
"""Record and inspect verification evidence without running the checks themselves."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import time
import unicodedata
import uuid

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from portable import configure_output, linked
from task_records import locked, valid_id
import requirements


RECORDS = ("docs", "ai", "verification")
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")
RUN_ID = re.compile(r"[0-9]{20}-[0-9a-f]{32}")
DIGEST = re.compile(r"[0-9a-f]{64}")
DEVICE = re.compile(r"CON|CONIN\$|CONOUT\$|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³]", re.I)
RESULTS = ("passed", "failed", "interrupted")


def label(value, field):
    if not isinstance(value, str) or not LABEL.fullmatch(value):
        raise ValueError(f"{field} must be a short label using letters, digits, '.', '_' or '-'.")
    return value


def input_paths(paths):
    if not paths or isinstance(paths, str):
        raise ValueError("Declare at least one input path.")
    result = set()
    prefixes = {}
    for path in paths:
        if not isinstance(path, str):
            raise ValueError("Input paths must be strings.")
        path = unicodedata.normalize("NFC", path)
        parts = path.split("/")
        if any(not part or part in {".", ".."} or part.endswith((".", " "))
               or any(char in '<>:"\\|?*' or not char.isprintable() for char in part)
               or DEVICE.fullmatch(part.split(".")[0].rstrip()) for part in parts):
            raise ValueError(f"Invalid project-relative input path: {path!r}.")
        if path in result:
            raise ValueError(f"Duplicate input path: {path!r}.")
        for index in range(1, len(parts) + 1):
            prefix = "/".join(parts[:index])
            if prefixes.setdefault(prefix.casefold(), prefix) != prefix:
                raise ValueError(f"Case-colliding input path: {path!r}.")
        result.add(path)
    if any(parent.as_posix() in result for path in result for parent in Path(path).parents):
        raise ValueError("An input file path cannot contain another input path.")
    return sorted(result)


def root_path(root):
    root = Path(root)
    if linked(root) or not root.is_dir():
        raise ValueError("Project root must be a real directory.")
    return root.resolve()


def entry_in(directory, part):
    """Match one exact portable spelling, even on a case-insensitive filesystem."""
    entries = os.listdir(directory)
    normalized = [(name, unicodedata.normalize("NFC", name)) for name in entries]
    matches = [(name, canonical) for name, canonical in normalized
               if canonical.casefold() == part.casefold()]
    if not matches:
        raise FileNotFoundError(part)
    if len(matches) != 1 or matches[0][1] != part:
        raise ValueError(f"Ambiguous or case-mismatched path component: {part!r}.")
    return matches[0][0]


def observed_state(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def read_input(root, path):
    parts = path.split("/")
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    no_follow = getattr(os, "O_NOFOLLOW", 0)
    if no_follow and os.open in os.supports_dir_fd and os.listdir in os.supports_fd:
        directory_flags = os.O_RDONLY | os.O_DIRECTORY | no_follow
        parent = os.open(root, directory_flags)
        try:
            for part in parts[:-1]:
                name = entry_in(parent, part)
                child = os.open(name, directory_flags, dir_fd=parent)
                os.close(parent)
                parent = child
            name = entry_in(parent, parts[-1])
            before = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if not stat.S_ISREG(before.st_mode):
                raise ValueError("Expected a regular file.")
            with os.fdopen(os.open(name, flags | no_follow, dir_fd=parent), "rb") as stream:
                return hash_input(stream, before)
        finally:
            os.close(parent)

    current = root
    for part in parts:
        current = current / entry_in(current, part)
        if linked(current):
            raise ValueError("Symbolic links and junctions are unsupported.")
    before = current.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError("Expected a regular file.")
    with os.fdopen(os.open(current, flags | no_follow), "rb") as stream:
        # Windows path and handle timestamps can use different semantics. Compare
        # identity across APIs, then compare timestamps within each API only.
        opened = os.fstat(stream.fileno())
        if not os.path.samestat(before, opened):
            raise ValueError("File replaced while it was being opened.")
        result = hash_input(stream, opened)
        if linked(current) or observed_state(current.lstat()) != observed_state(before):
            raise ValueError("Input path changed while it was being read.")
        return result


def hash_input(stream, before):
    state = observed_state(before)
    opened = os.fstat(stream.fileno())
    if not stat.S_ISREG(opened.st_mode) or observed_state(opened) != state:
        raise ValueError("File changed while it was being opened.")
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
    if observed_state(os.fstat(stream.fileno())) != state:
        raise ValueError("File changed while it was being read.")
    stamp = hashlib.sha256(repr(state).encode("ascii")).hexdigest()
    return {"sha256": digest.hexdigest(), "file_state": stamp}


def snapshot(root, paths, strict=False):
    inputs = {}
    for path in paths:
        try:
            inputs[path] = read_input(root, path)
        except FileNotFoundError:
            inputs[path] = {"issue": "missing"}
        except (OSError, ValueError) as error:
            if strict:
                if isinstance(error, ValueError):
                    raise ValueError(f"Invalid verification input {path!r}. {error}") from error
                raise ValueError(f"Cannot safely read verification input {path!r}.") from error
            inputs[path] = {"issue": "unreadable or unsafe"}
    return inputs


def record_dir(root, create=False):
    directory = root
    for part in RECORDS:
        try:
            directory = directory / entry_in(directory, part)
        except FileNotFoundError:
            if not create:
                return None
            (directory / part).mkdir(exist_ok=True)
            directory = directory / entry_in(directory, part)
        if linked(directory) or not directory.is_dir():
            raise ValueError("Verification storage must use real directories.")
    return directory


def publish(directory, key, filename, evidence):
    """Publish a complete immutable record, even when two writers finish a run."""
    with tempfile.TemporaryDirectory(prefix=".pending-", dir=directory) as work:
        staging = Path(work) / "record"
        staging.mkdir()
        with (staging / filename).open("w", encoding="utf-8", newline="\n") as stream:
            json.dump(evidence, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        target = directory / key
        if target.exists() or linked(target):
            raise ValueError(f"Verification record already exists: {key}.")
        try:
            staging.rename(target)
        except OSError as error:
            if target.exists() or linked(target):
                raise ValueError(f"Verification record already exists: {key}.") from error
            raise


def read_record(directory, filename):
    path = directory / filename
    if linked(directory) or not directory.is_dir() or linked(path) or not path.is_file():
        raise ValueError(f"Invalid verification record location: {directory.name}/{filename}.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeError, ValueError) as error:
        raise ValueError(f"Invalid verification record: {directory.name}/{filename}.") from error
    if not isinstance(data, dict) or data.get("schema") != 1:
        raise ValueError(f"Unsupported verification record: {directory.name}/{filename}.")
    return data


def description(how):
    if how is not None and (not isinstance(how, str) or not how.strip()
                            or len(how) > 500 or not how.isprintable()):
        raise ValueError("The check description must be a single line of 1 to 500 characters.")
    return how


def input_evidence(inputs, issues):
    if not isinstance(inputs, dict) or set(input_paths(list(inputs))) != inputs.keys():
        raise ValueError("Invalid input paths.")
    for item in inputs.values():
        if isinstance(item, dict):
            if item.get("issue") in issues and len(item) == 1:
                continue
            if (set(item) == {"sha256", "file_state"} and
                    all(isinstance(value, str) and DIGEST.fullmatch(value)
                        for value in item.values())):
                continue
        raise ValueError("Invalid input evidence.")
    return inputs


def read_start(directory, task=None):
    data = read_record(directory, "start.json")
    try:
        if data["run_id"] != directory.name:
            raise ValueError("Mismatched run ID.")
        label(data["task"], "Task")
        if task is not None and data["task"] != task:
            return None
        label(data["check"], "Check")
        if data["environment"] is not None:
            label(data["environment"], "Environment")
        description(data["how"])
        if "requirement" in data:
            entry = data["requirement"]
            if (not isinstance(entry, dict) or entry["task"] != data["task"]
                    or entry["id"] != data["check"] or entry["state"] != "active"
                    or type(entry["revision"]) is not int or entry["revision"] < 1
                    or (entry["target"] is not None and entry["target"] != data["environment"])):
                raise ValueError("Invalid requirement snapshot.")
            requirements.render(entry)
        if not isinstance(data["started_at"], str):
            raise ValueError("Invalid start time.")
        input_evidence(data["inputs"], ("missing",))
        validate_output_contract(data.get("outputs"), data.get("require_change", False),
                                 data.get("expected_sha256"))
        if "outputs" in data:
            if not isinstance(data["outputs"], list) or not data["outputs"]:
                raise ValueError("Invalid output paths.")
            input_paths([*data["inputs"], *data["outputs"]])
            baseline = input_evidence(data.get("output_baseline"), ("missing",))
            if sorted(baseline) != data["outputs"]:
                raise ValueError("Invalid output baseline.")
        if "from_check" in data:
            label(data["from_check"], "Producer")
            if (data["from_check"] == data["check"] or not isinstance(data.get("from_run"), str)
                    or not RUN_ID.fullmatch(data["from_run"])):
                raise ValueError("Invalid producer.")
    except (KeyError, ValueError) as error:
        raise ValueError(f"Invalid verification start record: {directory.name}.") from error
    return data


def read_finish(directory, started):
    if not directory.exists() and not linked(directory):
        return None
    data = read_record(directory, "record.json")
    try:
        result = data["result"]
        status = data["status"]
        if (data["run_id"] != started["run_id"] or result not in RESULTS
                or not isinstance(data["finished_at"], str)
                or not isinstance(data["reason"], str)):
            raise ValueError("Invalid finish metadata.")
        after = input_evidence(data["inputs"], ("missing", "unreadable or unsafe"))
        before = started["inputs"]
        if after.keys() != before.keys():
            raise ValueError("Mismatched finish input paths.")
        unstable = any(compare_inputs(before, after, compare_state=True))
        unstable |= bool(check_issues(data))
        if "outputs" in started or "outputs" in data:
            outputs = input_evidence(data.get("outputs"), ("missing", "unreadable or unsafe"))
            if sorted(outputs) != started.get("outputs"):
                raise ValueError("Mismatched finish output paths.")
            unstable |= bool(output_issues(started, outputs))
        expected = "stale" if result == "passed" and unstable else result
        if status != expected:
            raise ValueError("The recorded status conflicts with the input evidence.")
    except (KeyError, ValueError) as error:
        raise ValueError(f"Invalid verification finish record: {directory.parent.name}.") from error
    return data


def records(directory):
    if directory is None:
        return []
    return sorted(path.name for path in directory.iterdir() if RUN_ID.fullmatch(path.name))


def now():
    return datetime.now(timezone.utc).isoformat()


def matching_artifacts(inputs, outputs):
    return {path for path, info in inputs.items()
            if "sha256" in info and info["sha256"] == outputs.get(path, {}).get("sha256")}


def check_issues(evidence):
    """Keep process success separate from evidence that the intended tests ran."""
    for key in ("selected", "exit_code"):
        if key in evidence and (type(evidence[key]) is not int or evidence[key] < 0):
            raise ValueError(f"Invalid {key} evidence.")
    issues = []
    if evidence.get("selected") == 0:
        issues.append("No tests selected. Check the filter.")
    if evidence.get("exit_code"):
        issues.append(f"Command exited with {evidence['exit_code']}.")
    return issues


def validate_output_contract(outputs, require_change, expected):
    if type(require_change) is not bool or (require_change and not outputs):
        raise ValueError("--require-change needs at least one declared output.")
    if expected is not None and (not isinstance(expected, str) or not DIGEST.fullmatch(expected)
                                 or not isinstance(outputs, list) or len(outputs) != 1):
        raise ValueError("--expected-sha256 needs a lowercase SHA-256 digest and one output.")


def output_issues(started, outputs):
    issues = []
    for path, info in outputs.items():
        if "issue" in info:
            issues.append(f"Output {path!r} is {info['issue']}.")
        elif started["output_baseline"][path] == info:
            issues.append(f"Output {path!r} predates this attempt and was not updated.")
        elif started.get("require_change") and started["output_baseline"][path].get("sha256") == info["sha256"]:
            issues.append(f"Output {path!r} has unchanged content.")
        elif started.get("expected_sha256") and started["expected_sha256"] != info["sha256"]:
            issues.append(f"Output {path!r} differs from the expected content.")
    return issues


def start(root, task, check, paths, environment=None, how=None, outputs=None, from_check=None,
          require_change=False, expected_sha256=None):
    """Create a run and return its immutable ID."""
    root = root_path(root)
    label(task, "Task")
    label(check, "Check")
    if environment is not None:
        label(environment, "Environment")
    description(how)
    requirement = requirements.current(root, task).get(check) if valid_id(task) else None
    if requirement:
        if requirement["state"] == "retired":
            raise ValueError("This requirement is retired.")
        if requirement["target"] and requirement["target"] != environment:
            raise ValueError("Confirm the requirement target with a matching --environment.")
    inputs = snapshot(root, input_paths(paths), strict=True)
    validate_output_contract(outputs, require_change, expected_sha256)
    if outputs:
        outputs = input_paths(outputs)
        input_paths([*inputs, *outputs])
        baseline = snapshot(root, outputs, strict=True)
    if from_check is not None:
        label(from_check, "Producer")
        if from_check == check:
            raise ValueError("A check cannot consume its own output.")
        # Verify the source bytes without treating the launch machine as the build host.
        sources = {r["check"]: r for r in report(root, task, binding=True)}
        producer = sources.get(from_check)
        if (not producer or producer["status"] != "passed"
                or not matching_artifacts(inputs, producer["outputs"])):
            raise ValueError("Declare an input matching an available, verified output of --from-check.")
        parent = producer
        while parent:
            if parent["check"] == check:
                raise ValueError("Circular artifact dependency.")
            parent = sources.get(parent.get("from_check"))
    directory = record_dir(root, create=True)
    with locked(directory, "verification"):
        existing = records(directory)
        previous = int(existing[-1].split("-", 1)[0]) if existing else 0
        run_id = f"{max(time.time_ns(), previous + 1):020d}-{uuid.uuid4().hex}"
        evidence = {"schema": 1, "run_id": run_id, "task": task, "check": check,
                    "started_at": now(), "environment": environment, "how": how,
                    "inputs": inputs}
        if outputs:
            evidence.update(outputs=outputs, output_baseline=baseline)
            if require_change:
                evidence["require_change"] = True
            if expected_sha256:
                evidence["expected_sha256"] = expected_sha256
        if from_check:
            evidence.update(from_check=from_check, from_run=producer["run_id"])
        if requirement:
            evidence["requirement"] = requirement
        publish(directory, run_id, "start.json", evidence)
    return run_id


def compare_inputs(before, after, *, compare_state=False):
    for path in sorted(before.keys() | after.keys()):
        old, new = before.get(path), after.get(path)
        if old is None or new is None:
            yield f"Input list changed at {path!r}."
        elif old.get("issue") or new.get("issue"):
            yield f"Input {path!r} is {new.get('issue') or old['issue']} in the evidence."
        elif old["sha256"] != new["sha256"] or (
            compare_state and old["file_state"] != new["file_state"]
        ):
            yield f"Input {path!r} changed."


def finish(root, run_id, result, selected=None, exit_code=None):
    """Store the stated result and check whether a claimed pass has stable inputs."""
    if not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id):
        raise ValueError("Invalid verification run ID.")
    if result not in RESULTS:
        raise ValueError("Result must be passed, failed or interrupted.")
    root = root_path(root)
    directory = record_dir(root)
    if directory is None or not (directory / run_id).exists():
        raise ValueError(f"Unknown verification run ID: {run_id}.")
    run = directory / run_id
    before = read_start(run)
    if read_finish(run / "finish", before) is not None:
        raise ValueError(f"Verification run already finished: {run_id}.")
    after = snapshot(root, before["inputs"])
    changes = list(compare_inputs(before["inputs"], after, compare_state=True))
    outputs = snapshot(root, before.get("outputs", []))
    changes.extend(output_issues(before, outputs))
    observed = {k: v for k, v in (("selected", selected), ("exit_code", exit_code)) if v is not None}
    changes.extend(check_issues(observed))
    status = "stale" if result == "passed" and changes else result
    reasons = {"passed": "The check passed.", "failed": "The check failed.",
               "interrupted": "The run was interrupted."}
    reason = " ".join(changes) if status == "stale" else reasons[status]
    evidence = {"schema": 1, "run_id": run_id, "finished_at": now(), "result": result,
                "status": status, "reason": reason, "inputs": after, **observed}
    if outputs:
        evidence["outputs"] = outputs
    publish(run, "finish", "record.json", evidence)
    return evidence


def definitions(root, task=None):
    inventory = {}
    if task is None:
        tasks = requirements.tasks(root, inventory=inventory)
    else:
        tasks = [task] if valid_id(task) else []
    return {(name, check): entry for name in tasks
            for check, entry in requirements.current(root, name, inventory=inventory).items()}


def describe(entry):
    if not entry:
        return "unbound"
    suffix = f" on {entry['target']}" if entry["target"] else ""
    return f"r{entry['revision']}{suffix}"


def environments(pairs):
    result = {}
    for pair in pairs or ():
        key, _, value = pair.partition("=")
        label(key, "Check")
        label(value, "Environment")
        if key in result:
            raise ValueError(f"Duplicate environment for {key}.")
        result[key] = value
    return result


def report(root, task=None, environment=None, overrides=None, *, binding=False, scan=None):
    """Return one current row per task and check, with the most recent valid pass."""
    if task is not None:
        label(task, "Task")
    if environment is not None:
        label(environment, "Environment")
    root = root_path(root)
    directory = record_dir(root)
    latest = {}
    last_pass = {}
    proven = {}
    names = records(directory)
    for run_id in (scan.select("runs", names, task) if scan else names):
        run = directory / run_id
        started = read_start(run, task)
        if started is None:
            continue
        if scan:
            scan.stats["relevant"] += 1
        ended = read_finish(run / "finish", started)
        key = (started["task"], started["check"])
        current = {"start": started, "finish": ended}
        latest[key] = current
        if ended is not None and ended["status"] == "passed":
            last_pass[key] = current
            if ended.get("outputs"):
                proven[run_id] = (key, ended["outputs"])
    rows = []
    defined = definitions(root, task)
    for key in sorted(latest.keys() | defined.keys()):
        requirement = defined.get(key)
        if requirement and requirement["state"] == "retired":
            continue
        if key not in latest:
            rows.append({"task": key[0], "check": key[1], "run_id": None,
                         "environment": None, "how": None, "status": "pending",
                         "reason": "No attempt covers this requirement.", "needs_rerun": True,
                         "last_pass": None, "requirement": requirement, "outputs": {}})
            continue
        current = latest[key]
        started, ended = current["start"], current["finish"]
        previous = last_pass.get(key)
        expected = started["environment"]
        status = ended["status"] if ended is not None else "running"
        reason = ended["reason"] if ended is not None else "The run has no finish record."
        actual = snapshot(root, started["inputs"])
        outputs = (ended or {}).get("outputs", {})
        observed = (overrides or {}).get(key[1], environment)
        if status == "passed":
            differences = list(compare_inputs(started["inputs"], actual))
            differences.extend(message.replace("Input ", "Output ", 1) for message in
                               compare_inputs(outputs, snapshot(root, outputs)))
            if not binding and expected is not None and expected != observed:
                current_environment = repr(observed) if observed is not None else "unknown"
                differences.append(f"Expected environment {expected!r}. Current environment is "
                                   f"{current_environment}.")
            if differences:
                status, reason = "stale", " ".join(differences)
        elif previous is not None:
            differences = list(compare_inputs(previous["start"]["inputs"], actual))
            if differences:
                reason += " Since the last pass: " + " ".join(differences)
        bound = started.get("requirement")
        if bound != requirement:
            if status == "passed":
                status = "stale"
            reason += (f" Evidence covers {describe(bound)}. Current requirement: {describe(requirement)}."
                       if requirement else " Requirement record missing. Inspect its history.")
        rows.append({"task": key[0], "check": key[1], "run_id": started["run_id"],
                     "requirement": requirement, "outputs": outputs,
                     "from_check": started.get("from_check"), "from_run": started.get("from_run"),
                     "environment": expected, "how": started["how"], "status": status,
                     "reason": reason, "needs_rerun": status != "passed", "last_pass": previous})
    # Resolve chains in dependency order. A missing, circular or stale producer
    # cannot authorize reuse merely because its old file still exists.
    by_key = {(r["task"], r["check"]): r for r in rows}
    for row in rows:
        if row["status"] != "passed":
            continue
        seen = set()
        child = row
        while child.get("from_check"):
            key = (child["task"], child["check"])
            source = by_key.get((child["task"], child["from_check"]))
            inputs = latest[key]["start"]["inputs"]
            original, outputs = proven.get(child["from_run"], (None, {}))
            consumed = matching_artifacts(inputs, outputs)
            if (key in seen or not source or source["status"] != "passed"
                    or original != (child["task"], child["from_check"])
                    or child["from_run"] >= child["run_id"]
                    or not consumed or not consumed <= matching_artifacts(inputs, source["outputs"])):
                row.update(status="stale", needs_rerun=True,
                           reason=f"Recheck output from {child['from_check']} before reuse.")
                break
            seen.add(key)
            child = source
    return rows


def impact(rows):
    groups = {name: [] for name in ("reuse", "verify", "rerun", "confirm with owner")}
    for row in rows:
        groups[action(row)].append(f"{row['task']}/{row['check']}")
    return groups


def action(row):
    if row["status"] == "pending":
        return "verify"
    if row["status"] == "running":
        return "confirm with owner"
    return "rerun" if row["needs_rerun"] else "reuse"


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path)
    subcommands = parser.add_subparsers(dest="action", required=True)
    begin = subcommands.add_parser("start", help="Snapshot the inputs before running a check.")
    begin.add_argument("--task", required=True)
    begin.add_argument("--check", required=True)
    begin.add_argument("--input", action="append", required=True)
    begin.add_argument("--output", action="append", help="expected project-relative artifact path")
    begin.add_argument("--require-change", action="store_true", help="require changed content in each output")
    begin.add_argument("--expected-sha256", help="expected content digest for a single output")
    begin.add_argument("--from-check", help="check whose verified output must match an input")
    begin.add_argument("--environment", help="Optional non-secret environment label.")
    begin.add_argument("--how", help="Optional non-secret description of the check.")
    end = subcommands.add_parser("finish", help="Record a result for a run.")
    end.add_argument("run_id")
    end.add_argument("--result", required=True, choices=RESULTS)
    end.add_argument("--selected", type=int, help="observed number of tests selected")
    end.add_argument("--exit-code", type=int, help="observed command exit code")
    view = subcommands.add_parser("report", help="Show the latest result of each recorded check.")
    view.add_argument("--task")
    view.add_argument("--environment", help="Non-secret label for the current environment.")
    view.add_argument("--check-environment", action="append", metavar="CHECK=LABEL")
    view.add_argument("--impact", action="store_true", help="group current checks by next action")
    view.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        if args.action == "start":
            print(start(args.root, args.task, args.check, args.input, args.environment, args.how,
                        args.output, args.from_check, args.require_change, args.expected_sha256))
        elif args.action == "finish":
            result = finish(args.root, args.run_id, args.result, args.selected, args.exit_code)
            print(f"{result['status']}: {result['reason']}")
        else:
            rows = report(args.root, args.task, args.environment, environments(args.check_environment))
            if args.impact:
                groups = impact(rows)
                if args.json:
                    print(json.dumps(groups, indent=2))
                else:
                    for name, checks in groups.items():
                        print(f"{name}: {', '.join(checks) or 'none'}")
            elif args.json:
                print(json.dumps(rows, indent=2, ensure_ascii=False))
            elif not rows:
                print("No verification runs found.")
            else:
                for row in rows:
                    print(f"{row['task']} / {row['check']}: {row['status']} ({action(row)}). "
                          f"{row['reason']}")
                    if row["requirement"]:
                        entry = row["requirement"]
                        print(f"  Requirement {describe(entry)}: {entry['text']}")
                    for path, info in row["outputs"].items():
                        print(f"  Output: {path} ({info.get('sha256') or info.get('issue')})")
                    if row.get("from_check"):
                        print(f"  Uses: {row['from_check']} ({row['from_run']})")
                    if row["how"]:
                        print(f"  Check: {row['how']}")
                    if row["last_pass"]:
                        previous = row["last_pass"]["start"]["run_id"]
                        print(f"  Last pass: {previous}")
    except (OSError, ValueError) as error:
        parser.exit(2, f"error: {error}\n")


if __name__ == "__main__":
    main()
