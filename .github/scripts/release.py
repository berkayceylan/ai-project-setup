"""Build a deterministic candidate, test it as an artifact, then publish that exact candidate."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import zipfile

SKILL = Path("ai-project-setup")
ENTRY = SKILL / "SKILL.md"
CLAUDE = Path(".claude-plugin/plugin.json")
PLUGIN = Path(".github/plugin.json")
OUT = Path(os.environ.get("CANDIDATE_DIR", "candidate")).resolve()
ARCHIVE = OUT / "ai-project-setup.zip"
BUNDLE = OUT / "candidate.bundle"
REPO = os.environ.get("GITHUB_REPOSITORY", "berkayceylan/ai-project-setup")
SEMVER = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
FIELD = re.compile(r'^  version: "(' + SEMVER + ')"$', re.M)


def check(condition, message):
    if not condition:
        raise SystemExit(message)


def command(*args, **kwargs):
    return subprocess.check_output(args, text=True, timeout=100, **kwargs).strip()


def git(*args, **kwargs):
    return command("git", *args, **kwargs)


def json_file(path):
    return json.loads(path.read_text(encoding="utf-8"))


def version():
    fields = FIELD.findall(ENTRY.read_text(encoding="utf-8").split("---", 2)[1])
    check(len(fields) == 1, "Expected a single quoted metadata.version in SKILL.md")
    return fields[0]


def bump(old, level):
    parts = list(map(int, old.split(".")))
    index = ("major", "minor", "patch").index(level)
    parts[index] += 1
    return ".".join(map(str, parts[:index + 1] + [0] * (2 - index)))


def release_version(old, level, rollback, target):
    if not target:
        return bump(old, "patch" if rollback else level)
    check(not rollback, "Choose either a target version or a rollback")
    check(re.fullmatch("v" + SEMVER, target), "Expected a stable vX.Y.Z target")
    new = target[1:]
    check(tuple(map(int, new.split("."))) > tuple(map(int, old.split("."))),
          f"Target must be newer than v{old}")
    return new


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_zip(path, files):
    # Fixed timestamps, ordering and stored bytes make retries independent of zlib and umask.
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    with zipfile.ZipFile(path) as archive:
        check(archive.testzip() is None and set(archive.namelist()) == set(files), "Invalid package")
        for name, data in files.items():
            check(archive.read(name) == data, f"Corrupt entry {name}")


def package():
    files = {}
    for name in git("ls-files", "-z", "--", str(SKILL)).split("\0"):
        if name:
            path = Path(name)
            check(path.is_file() and not path.is_symlink(), f"Unexpected path {name}")
            files[name] = path.read_bytes()
    check(files["ai-project-setup/LICENSE"] == Path("LICENSE").read_bytes(), "License mismatch")
    check(all(json_file(p)["version"] == version() for p in (CLAUDE, PLUGIN)), "Manifest version drift")
    write_zip(ARCHIVE, files)
    plugin = {"skills/" + name: data for name, data in files.items()}
    for name in ("README.md", "LICENSE", "PRIVACY.md"):
        plugin[name] = Path(name).read_bytes()
    plugin["plugin.json"] = PLUGIN.read_bytes()
    plugin["assets/icon.svg"] = Path(".github/icon.svg").read_bytes()
    write_zip(OUT / "ai-project-setup-plugin.zip", plugin)
    with zipfile.ZipFile(OUT / "ai-project-setup-plugin.zip") as zipped:
        check(json.loads(zipped.read("plugin.json"))["version"] == version(), "Plugin version mismatch")
        for key in ("composerIcon", "logo"):
            name = json_file(PLUGIN)["extensions"]["com.openai"]["interface"][key]
            check(name.removeprefix("./") in zipped.namelist(), "Missing plugin image")
    # Retain versioned downloads for existing consumers without rebuilding the package.
    (OUT / f"ai-project-setup-v{version()}.zip").write_bytes(ARCHIVE.read_bytes())
    (OUT / "SHA256SUMS").write_text("".join(
        f"{digest(path)}  {path.name}\n" for path in sorted(OUT.glob("*.zip"))), encoding="utf-8")


def prepare(level, rollback, target=""):
    check(not git("status", "--porcelain", "--untracked-files=no"), "Expected a clean checkout")
    old = version()
    new = release_version(old, level, rollback, target)
    base = git("rev-parse", "HEAD")
    git("merge-base", "--is-ancestor", "refs/tags/v" + old, base)
    OUT.mkdir(parents=True, exist_ok=True)
    check(not list(OUT.iterdir()), "Use a clean artifact directory")
    tag = "v" + new
    if rollback:
        check(re.fullmatch("v" + SEMVER, rollback), "Expected a stable vX.Y.Z tag")
        check(tuple(map(int, rollback[1:].split("."))) < tuple(map(int, old.split("."))),
              "Select an earlier stable release")
        git("merge-base", "--is-ancestor", "refs/tags/" + rollback, base)
        git("restore", "--source=refs/tags/" + rollback, "--staged", "--worktree", "--",
            str(SKILL), "tests")
        check(version() == rollback[1:], "Rollback tag and version disagree")
    body = FIELD.sub(f'  version: "{new}"', ENTRY.read_text(encoding="utf-8"), count=1)
    body = re.sub(r"^# AI Project Setup(?: · v[0-9.]+)?$", f"# AI Project Setup · {tag}", body,
                  count=1, flags=re.M)
    check(f"# AI Project Setup · {tag}\n" in body, "Expected release heading")
    ENTRY.write_text(body, encoding="utf-8")
    for path in (CLAUDE, PLUGIN):
        metadata = json_file(path)
        metadata["version"] = new
        path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    subjects = git("log", "--no-merges", "--format=%s", f"v{old}..{base}").splitlines()
    notes = [f"Restore the skill and matching tests from {rollback} as a new patch."] if rollback else subjects
    changes = "\n".join(f"- {line}" for line in notes) or "- Refresh the distribution packages."
    entry = f"## {tag}\n\n{changes}\n\n[Compare with v{old}](https://github.com/{REPO}/compare/v{old}...{tag})"
    history = Path("CHANGELOG.md")
    previous = history.read_text(encoding="utf-8").removeprefix("# Changelog\n\n") if history.exists() else ""
    content = "\n\n".join(filter(None, ("# Changelog", entry, previous.rstrip())))
    history.write_text(content + "\n", encoding="utf-8")
    git("add", "--", str(ENTRY), str(PLUGIN), str(CLAUDE), str(history))
    git("diff", "--cached", "--check")
    package()
    notes = (entry + f"\n\n[Installation](https://github.com/{REPO}/blob/{tag}/README.md#quick-install)"
             f" · [Skill ZIP](https://github.com/{REPO}/releases/download/{tag}/ai-project-setup.zip)"
             f"\n\nThe plugin ZIP is for a separate plugin submission. Use the skill ZIP for manual installation."
             f"\n\nSkill ZIP SHA-256: `{digest(ARCHIVE)}`\n")
    (OUT / "notes.md").write_text(notes, encoding="utf-8")
    # A rerun on the same dispatch SHA must resolve to the same commit, even after a partial push.
    stamp = str(int(git("show", "-s", "--format=%ct", base)) + 1) + " +0000"
    env = os.environ.copy()
    for role in ("AUTHOR", "COMMITTER"):
        env.update({f"GIT_{role}_NAME": "github-actions[bot]",
                    f"GIT_{role}_EMAIL": "41898282+github-actions[bot]@users.noreply.github.com",
                    f"GIT_{role}_DATE": stamp})
    sha = git("commit-tree", git("write-tree"), "-p", base, "-m", "Release " + tag, env=env)
    git("update-ref", "refs/heads/release-candidate", sha)
    git("bundle", "create", str(BUNDLE), "refs/heads/release-candidate", "^" + base)
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a", encoding="utf-8") as output:
        for key, value in (("tag", tag), ("sha", sha), ("digest", digest(OUT / "SHA256SUMS"))):
            print(f"{key}={value}", file=output)
    print(tag, sha, digest(ARCHIVE))


def verify():
    sha = os.environ["CANDIDATE_SHA"]
    check(re.fullmatch("[a-f0-9]{40}", sha), "Invalid candidate commit")
    sums = OUT / "SHA256SUMS"
    check(digest(sums) == os.environ["SUMS_SHA"], "Artifact checksums changed")
    for line in sums.read_text(encoding="utf-8").splitlines():
        expected, name = line.split("  ")
        check(digest(OUT / name) == expected, f"Unexpected contents for {name}")
    git("fetch", "--no-tags", str(BUNDLE), "refs/heads/release-candidate")
    check(git("rev-parse", "FETCH_HEAD") == sha and git("rev-parse", sha + "^") == git("rev-parse", "HEAD"),
          "Unexpected release candidate or parent")
    return sha


def test_tree():
    sha = verify()
    dest = OUT.parent / "test-project"
    dest.mkdir()
    tests = subprocess.check_output(["git", "archive", "--format=zip", sha, "tests"])
    with zipfile.ZipFile(io.BytesIO(tests)) as archive:
        archive.extractall(dest)
    with zipfile.ZipFile(ARCHIVE) as archive:
        archive.extractall(dest)
    subprocess.run([os.sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
                   check=True, cwd=dest)


def publish():
    sha = verify()
    tag = os.environ["RELEASE_TAG"]
    check(re.fullmatch("v" + SEMVER, tag), "Invalid tag")
    check(git("show", "-s", "--format=%s", sha) == "Release " + tag, "Unexpected release tag")
    refs = {ref: oid for oid, ref in (line.split() for line in
            git("ls-remote", "origin", "refs/heads/main", f"refs/tags/{tag}").splitlines())}
    existing = refs.get(f"refs/tags/{tag}")
    # A new dispatch cannot leapfrog a previous run that pushed refs but stopped at its draft.
    latest = command("gh", "release", "view", "--json", "tagName", "--jq", ".tagName")
    check(latest == "v" + version() or (existing == sha and latest == tag),
          "An earlier release is incomplete or this run is stale. Resume the original workflow.")
    check(not existing or existing == sha, "Refusing to replace another tag")
    check(refs["refs/heads/main"] in (sha, git("rev-parse", "HEAD")),
          "main advanced. Dispatch a fresh run from the latest main.")
    if not existing:
        git("push", "--atomic", "origin", f"{sha}:refs/heads/main", f"{sha}:refs/tags/{tag}")
    else:
        check(refs["refs/heads/main"] == sha, "Tag exists but main does not match")
        print("Reusing the published commit and tag")

    def get_release():
        return json.loads(command("gh", "release", "view", tag, "--json",
                                  "isDraft,isPrerelease,assets,targetCommitish,url"))

    listings = json.loads(command("gh", "release", "list", "--limit", "100", "--json", "tagName"))
    if not any(row["tagName"] == tag for row in listings):
        command("gh", "release", "create", tag, "--verify-tag", "--draft", "--target", sha,
                "--title", f"AI Project Setup {tag}", "--notes-file", str(OUT / "notes.md"))
    current = get_release()
    check(not current["isPrerelease"], "Refusing to modify a pre-release")
    files = [OUT / name.split("  ")[1] for name in (OUT / "SHA256SUMS").read_text().splitlines()]
    files.append(OUT / "SHA256SUMS")
    expected = {p.name: "sha256:" + digest(p) for p in files}
    check(all(a["name"] in expected for a in current["assets"]), "Unexpected draft asset")
    for path in files:
        found = next((a for a in current["assets"] if a["name"] == path.name), None)
        if found:
            check(found["digest"] == "sha256:" + digest(path), f"Conflicting release asset {path.name}")
            print("Reusing", path.name)
        else:
            check(current["isDraft"], "Published release is missing an asset. Inspect before changing it.")
            command("gh", "release", "upload", tag, str(path))
    uploaded = {a["name"]: a["digest"] for a in get_release()["assets"]}
    check(uploaded == expected, "Uploaded files differ from the tested release")
    if current["isDraft"]:
        command("gh", "release", "edit", tag, "--draft=false", "--latest")
    check(command("gh", "release", "view", "--json", "tagName", "--jq", ".tagName") == tag,
          "Latest release does not match the candidate")
    print(current["url"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("prepare", "test", "publish"))
    parser.add_argument("--bump", choices=("major", "minor", "patch"), default="patch")
    parser.add_argument("--rollback", default="")
    parser.add_argument("--target", default="", help="stable release tag to prepare (for example v1.8.0)")
    args = parser.parse_args()
    if args.step == "prepare":
        prepare(args.bump, args.rollback, args.target)
    elif args.step == "test":
        test_tree()
    else:
        publish()
