"""Check a private proposal against the owner's explicitly confirmed local rules."""

import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from discovery import project_root
from parallel import overlaps, scope
from portable import linked
from record_map import portable_part, read_private, scalar

FIELDS = {"language", "routing", "approval", "external"}
OPTIONS = {"approval": ("required", "none"), "external": ("disabled", "enabled")}


def check_paths(root, names, blocked=None):
    if not isinstance(names, list):
        raise ValueError("expected an array of project-relative paths")
    for name in names:
        scope(name)
        path = root
        for part in name.split("/"):
            portable_part(part)
            path /= part
            if linked(path):
                if blocked is None:
                    raise ValueError("linked paths in current rules cannot be verified")
                blocked.add(name)
                break
    return names


def check_policy(root, source):
    if source is None:
        return {"state": "unverified", "conflicts": [], "unknown": []}
    root = project_root(root)
    policy = read_private(root, source)
    if set(policy) != {"current", "proposed"}:
        raise ValueError("supply current and proposed policy objects")
    current, proposed = policy["current"], policy["proposed"]
    if (not isinstance(current, dict) or not isinstance(proposed, dict) or not proposed
            or current.keys() - FIELDS - {"writable", "read_only"}
            or proposed.keys() - FIELDS - {"writes"}):
        raise ValueError("invalid policy fields or empty proposal")
    for settings in (current, proposed):
        for key in FIELDS.intersection(settings):
            value = scalar(settings[key])
            if value != settings[key] or (key in OPTIONS and value not in OPTIONS[key]):
                raise ValueError("invalid policy value")
    conflicts, unknown = [], []
    for key in sorted(FIELDS.intersection(proposed)):
        if key not in current:
            unknown.append(key)
        elif current[key].casefold() != proposed[key].casefold():
            if key in OPTIONS and proposed[key] == OPTIONS[key][0]:
                continue  # Retaining approvals or disabling an external service is safer.
            conflicts.append({"field": key, "reason": "proposal changes a confirmed constraint"})
    writable = check_paths(root, current.get("writable", []))
    protected = [scope(name) for name in check_paths(root, current.get("read_only", []))]
    redirects = set()
    for name in check_paths(root, proposed.get("writes", []), redirects):
        if name in redirects:
            reason = "linked path cannot be trusted"
        elif overlaps([scope(name)], protected):
            reason = "overlaps a protected path"
        elif "writable" not in current or "read_only" not in current:
            if "writes" not in unknown:
                unknown.append("writes")
            continue
        elif any(name == parent or name.startswith(parent + "/") for parent in writable):
            continue
        else:
            reason = "outside the permitted scope"
        conflicts.append({"field": "writes", "path": name, "reason": reason})
    state = "blocked" if conflicts else "review" if unknown else "compatible"
    return {"state": state, "conflicts": conflicts, "unknown": unknown}
