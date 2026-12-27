"""Read public indexes without installing again. Collect outcomes for the Actions summary."""

from functools import lru_cache
import hashlib
import html
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

REPO = "berkayceylan/ai-project-setup"
ROOT = "https://github.com/" + REPO
SKILL = "ai-project-setup"
SKILLS = f"https://www.skills.sh/{REPO}/{SKILL}"
SKILLS_FILES = f"https://www.skills.sh/api/download/{REPO}/{SKILL}"
AWESOME = f"https://www.awesomeskills.dev/en/skill/{SKILL}-{SKILL}"
AGENTSKILL = f"https://agentskill.sh/@{REPO}"
FINDSKILLS = "https://findskills.co/skills/"
SKILLBOARD = f"https://www.skillboard.lol/search?q={SKILL}"
MP = "https://skillsmp.com/api/v1/skills/search?creator=berkayceylan&q=ai-project-setup"

STATUS_RESPONSE_BYTES = 2_000_000


class ResponseTooLarge(ValueError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url, key=None):
    headers = {"User-Agent": "ai-project-setup-index-check"}
    opener = urlopen
    if key:
        # Never forward a directory credential to a redirect target.
        if url != MP:
            raise ValueError("Unexpected authenticated URL")
        headers["Authorization"] = "Bearer " + key
        opener = build_opener(NoRedirect).open
    with opener(Request(url, headers=headers), timeout=15) as response:
        data = response.read(STATUS_RESPONSE_BYTES + 1)
    if len(data) > STATUS_RESPONSE_BYTES:
        raise ResponseTooLarge(f"response exceeds {STATUS_RESPONSE_BYTES:,} bytes")
    return data.decode("utf-8")


def page_status(page, tag):
    page = re.sub(r"<(script|style|noscript)\b[^>]*>.*?</\1>", " ", page, flags=re.I | re.S)
    if not re.search(r"""<a\b[^>]*\bhref=["']""" + re.escape(ROOT) + r"""(?:/|["'])""", page):
        return "repository match unconfirmed"
    headings = re.findall(r"<h[1-6]\b[^>]*>(.*?)</h[1-6]>", page, flags=re.I | re.S)
    versions = set()
    for heading in headings:
        title = " ".join(html.unescape(re.sub("<[^>]+>", " ", heading)).split())
        match = re.fullmatch(r"AI Project Setup · (v\d+\.\d+\.\d+)", title)
        if match:
            versions.add(match[1])
    if len(versions) != 1:
        return "page found, indexed version unavailable"
    visible = versions.pop()
    return "heading shows " + tag if visible == tag else "index still shows " + visible


@lru_cache(maxsize=1)
def tagged_files(tag):
    """Compare with the release tag even when the daily job runs on a newer main."""
    data = gh_query("api", f"repos/{REPO}/git/trees/{tag}?recursive=1")
    prefix = SKILL + "/"
    files = {item["path"][len(prefix):]: item["sha"] for item in data["tree"]
             if item["type"] == "blob" and item["path"].startswith(prefix)}
    if data["truncated"] or "SKILL.md" not in files:
        raise ValueError("Incomplete release tree")
    return files


def snapshot_status(tag, rows, content_key):
    # Treat external text as inert data. No extraction, path traversal or execution.
    files = {}
    for row in rows:
        path, text = row["path"], row[content_key]
        if not isinstance(path, str) or not isinstance(text, str) or path in files:
            return "invalid or duplicate directory files"
        files[path] = text
    header = files.get("SKILL.md", "").splitlines()
    version = "version unavailable"
    if header[:1] == ["---"] and "---" in header[1:]:
        fields = header[1:header.index("---", 1)]
        versions = [m[1] for line in fields if (m := re.fullmatch(r'  version: "(\d+\.\d+\.\d+)"', line))]
        if len(versions) == 1:
            version = "v" + versions[0]
    try:
        expected = tagged_files(tag)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return f"{version} · {len(files)} files · release comparison unavailable"
    matches = 0
    for name in files.keys() & expected.keys():
        raw = files[name].encode("utf-8")
        # Git blob object IDs for the tagged tree, independent of file permissions.
        blob = f"blob {len(raw)}\0".encode() + raw
        matches += hashlib.sha1(blob, usedforsecurity=False).hexdigest() == expected[name]
    missing = len(expected.keys() - files.keys())
    extra = len(files.keys() - expected.keys())
    changed = len(expected) - matches - missing
    if matches == len(expected) and not extra and version == tag:
        return f"verified {tag} · all {matches} files match"
    result = f"{version} · {matches}/{len(expected)} files match"
    for number, label in ((missing, "missing"), (changed, "changed"), (extra, "extra")):
        if number:
            result += f" · {number} {label}"
    return result


def skills_download(tag):
    return snapshot_status(tag, json.loads(fetch(SKILLS_FILES))["files"], "contents")


def agentskill(tag):
    data = json.loads(fetch("https://agentskill.sh/api/skills/" + REPO.replace("/", "%2F")))["data"]
    if (data.get("repositoryUrl") != ROOT or data.get("githubPath") != SKILL + "/SKILL.md"
            or not data.get("isActive")):
        return "active repository match unconfirmed"
    entry = {"path": "SKILL.md", "content": data["skillMd"]}
    return snapshot_status(tag, [entry, *data["skillFiles"]], "content")


def skillsmp(tag):
    data = json.loads(fetch(MP, os.environ.get("SKILLSMP_API_KEY")))["data"]
    for row in data["skills"]:
        url = row.get("githubUrl", "").rstrip("/")
        if row.get("name") == SKILL and (url == ROOT or url.startswith(ROOT + "/")):
            # A related skill on the detail page can carry another version.
            if row.get("version") in (tag, tag[1:]):
                return "indexed, reported version " + tag
            return "indexed, version unconfirmed"
    page = data.get("pagination", {})
    if page.get("hasNext") or page.get("isCapped") or page.get("totalIsExact") is False:
        return "incomplete results, visibility unknown"
    return "no exact match yet"


def gh_query(*args):
    env = {k: os.environ[k] for k in ("PATH", "HOME", "GH_TOKEN") if k in os.environ}
    return json.loads(subprocess.check_output(
        ["gh", *args], text=True, timeout=30, stderr=subprocess.PIPE, env=env))


def search_result(data, key, target):
    if any(row[key] == target for row in data["items"]):
        return "indexed"
    if data["incomplete_results"] or data.get("total_count", 0) > len(data["items"]):
        return "incomplete results, visibility unknown"
    return "no exact match yet"


def github_repository(tag):
    try:
        data = gh_query("api", "-X", "GET", "search/repositories", "-f",
                        f"q={SKILL} in:name user:berkayceylan")
        return search_result(data, "full_name", REPO)
    except subprocess.CalledProcessError as error:
        return "unavailable (" + github_error(error) + ")"


def github(tag):
    # The CLI drops the REST API's incomplete_results flag. Check empty results separately.
    path = SKILL + "/SKILL.md"
    try:
        rows = gh_query("skill", "search", SKILL, "--owner", "berkayceylan", "--json", "repo,path")
        if any(row["repo"] == REPO and row["path"] == path for row in rows):
            return "indexed, see gh installation for version"
        result = "no CLI match"
    except subprocess.CalledProcessError as error:
        result = "CLI unavailable (" + github_error(error) + ")"
        if "HTTP 429" in result or "rate limited" in result:
            return result
    try:
        data = gh_query("api", "-X", "GET", "search/code", "-f",
                        f"q=filename:SKILL.md repo:{REPO} {SKILL}")
        code = search_result(data, "path", path)
    except subprocess.CalledProcessError as error:
        code = "unavailable (" + github_error(error) + ")"
    if "HTTP 429" in code or "rate limited" in code:
        code += " · retry gh skill search locally"
    return result + " · code search " + code


def github_error(error):
    # Keep raw diagnostic text, tokens and arbitrary response bodies out of the report.
    if "rate limit" in (error.stderr or "").lower() and "HTTP 429" not in error.stderr:
        return "rate limited"
    match = re.search(r"HTTP [0-9]{3}", error.stderr or "")
    return match[0] if match else f"CLI exit {error.returncode}"


def skills_search(tag):
    data = json.loads(fetch("https://www.skills.sh/api/search?q=ai-project-setup&owner=berkayceylan&limit=10"))
    if any(item.get("source") == REPO and item.get("skillId") == SKILL for item in data["skills"]):
        return "indexed"
    return "no exact search match yet"


def findskills(tag):
    cards = re.findall(r'<a\b[^>]*href="/skills/[^"]+"[^>]*>', fetch(FINDSKILLS))
    if not cards:
        return "catalog format unrecognized"
    for card in cards:
        if ('data-author="berkayceylan"' in card.lower() and
                f'href="/skills/{SKILL}"' in card.lower()):
            return "listed, version unconfirmed"
    return "no exact catalog match yet"


def skillboard(tag):
    page = fetch(SKILLBOARD)
    if f'href="/skills/{REPO}/' in page:
        return "repository listed, version unconfirmed"
    if "results found" in page or "result found" in page:
        return "no exact search match yet"
    return "search format unrecognized"


CHECKS = {
    "GitHub repository search": (f"https://github.com/search?q=user%3Aberkayceylan+{SKILL}&type=repositories", github_repository),
    "GitHub skill search": (f"https://github.com/search?q=repo%3A{REPO}+path%3ASKILL.md&type=code", github),
    "skills.sh page": (SKILLS, lambda tag: page_status(fetch(SKILLS), tag)),
    "skills.sh download": (SKILLS_FILES, skills_download),
    "skills.sh search": ("https://www.skills.sh/?q=ai-project-setup", skills_search),
    "SkillsMP": (MP, skillsmp),
    "Awesome Skills": (AWESOME, lambda tag: page_status(fetch(AWESOME), tag)),
    "AgentSkill.sh listing": (AGENTSKILL, agentskill),
    "FindSkills": (FINDSKILLS, findskills),
    "Skillboard": (SKILLBOARD, skillboard),
}


def indexes(followup=False):
    report = {}
    for name, (_, probe) in CHECKS.items():
        for attempt in range(2):
            try:
                report[name] = probe(os.environ["RELEASE_TAG"])
                break
            except (OSError, ValueError, AttributeError, KeyError, TypeError, subprocess.SubprocessError) as error:
                if isinstance(error, HTTPError) and error.code in (403, 429):
                    report[name] = f"unverified (HTTP {error.code})"
                    break
                reason = str(error) if isinstance(error, ResponseTooLarge) else type(error).__name__
                report[name] = f"unverified ({reason})"
                if not attempt:
                    time.sleep(2)
        print(name, report[name])
    if followup:
        tag = os.environ["RELEASE_TAG"]
        rows = [f"# [Directory checks · {tag}]({ROOT}/releases/tag/{tag})", "",
                "| Channel | Outcome |", "| --- | --- |", *index_rows(report)]
        Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text("\n".join(rows) + "\n", encoding="utf-8")
        return
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print("report=" + json.dumps(report), file=output)


def index_rows(results):
    for name, (link, _) in CHECKS.items():
        yield f"| [{name}]({link}) | {results.get(name, 'not checked')} |"


def summary():
    jobs = json.loads(os.environ["RESULTS"])
    dry = os.environ.get("DRY_RUN") == "true"
    tag = jobs["prepare"]["outputs"].get("tag") or "candidate"
    published = jobs["publish"]["result"] == "success"
    release = ROOT + "/releases/tag/" + tag
    lines = ["# " + ("Dry run" if dry else "Release") + " · " + tag, "",
             " · ".join(f"{name} **{job['result']}**" for name, job in jobs.items()),
             "", "| Installation | Candidate | Public |", "| --- | --- | --- |"]
    def report(job, field):
        return json.loads(jobs[job]["outputs"].get(field) or "{}")

    local, live = report("prepare", "installs"), report("verify", "installs")
    for name in ("zip", "npx", "gh", "codex"):
        values = [str(d.get(name, "not run")).split(":")[0] for d in (local, live)]
        lines.append(f"| {name} | {values[0]} | {values[1]} |")
    lines += ["", "Codex skill-installer needs a public GitHub ref. Its test runs after publication.",
              "", "| Channel | Outcome |", "| --- | --- |"]
    if published:
        lines.append(f"| [GitHub Release]({release}) | Published · [ZIP]({release.replace('/tag/', '/download/')}/ai-project-setup.zip) · [checksums]({release.replace('/tag/', '/download/')}/SHA256SUMS) |")
    else:
        lines.append(f"| [GitHub Releases]({ROOT}/releases) | {jobs['publish']['result']} |")
    lines.extend(index_rows(report("verify", "indexes")))
    lines += [
        f"| [Claude Code marketplace]({ROOT}/tree/main/.claude-plugin) | {'Manifest published' if published else 'No publication confirmed'} |",
        "| [Claude Directory](https://claude.ai/directory/manage) | Portal review required, listing unverified |",
        "| [ChatGPT and Codex](https://platform.openai.com/plugins) | Publisher approval required, listing unverified |",
        "", f"[Run and artifacts]({ROOT}/actions/runs/{os.environ['GITHUB_RUN_ID']}) · [Release guide]({ROOT}/blob/main/RELEASING.md)",
        "External indexes can lag. A direct page alone does not establish keyword visibility.",
    ]
    Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1] == "summary":
        summary()
    else:
        indexes(followup=sys.argv[1] == "followup")
