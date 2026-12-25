"""Read public indexes without installing again. Collect outcomes for the Actions summary."""

import html
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.request import Request, urlopen

REPO = "berkayceylan/ai-project-setup"
ROOT = "https://github.com/" + REPO
SKILL = "ai-project-setup"
SKILLS = f"https://www.skills.sh/{REPO}/{SKILL}"
MP = "https://skillsmp.com/api/v1/skills/search?creator=berkayceylan&q=ai-project-setup"


def fetch(url, key=None):
    headers = {"User-Agent": "ai-project-setup-index-check"}
    if key:
        headers["Authorization"] = "Bearer " + key
    with urlopen(Request(url, headers=headers), timeout=12) as response:
        return response.read(2_000_000).decode("utf-8")


def page_status(page, tag):
    text = " ".join(html.unescape(re.sub("<[^>]+>", " ", page)).split())
    if REPO not in text and ROOT not in page:
        return "repository match unconfirmed"
    match = re.search(r"AI Project Setup · (v\d+\.\d+\.\d+)", text)
    if not match:
        return "page found, indexed version unavailable"
    return "verified " + tag if match[1] == tag else "index still shows " + match[1]


def skillsmp(tag):
    rows = json.loads(fetch(MP, os.environ.get("SKILLSMP_API_KEY")))["data"]["skills"]
    for row in rows:
        if row.get("name") == SKILL and row.get("githubUrl", "").startswith(ROOT + "/"):
            if row.get("version") == tag[1:]:
                return "verified " + tag
            url = row.get("skillUrl", "")
            if url.startswith("https://skillsmp.com/"):
                try:
                    return page_status(fetch(url), tag)
                except OSError:
                    pass
            return "indexed, version unconfirmed"
    return "no exact match yet"


def github(tag):
    rows = json.loads(subprocess.check_output(
        ["gh", "skill", "search", SKILL, "--owner", "berkayceylan", "--json", "repo,path,skillName"],
        text=True, timeout=30, stderr=subprocess.DEVNULL,
        env={k: os.environ[k] for k in ("PATH", "HOME", "GH_TOKEN") if k in os.environ}))
    return ("indexed, see gh installation for version" if any(
        row["repo"] == REPO and row["path"] == SKILL + "/SKILL.md" for row in rows)
            else "no exact search match yet")


def skills_search(tag):
    data = json.loads(fetch("https://www.skills.sh/api/search?q=ai-project-setup&owner=berkayceylan&limit=10"))
    if any(item.get("source") == REPO and item.get("skillId") == SKILL for item in data["skills"]):
        return "indexed"
    return "no exact search match yet"


CHECKS = {
    "GitHub skill search": (ROOT + "/search?q=ai-project-setup", github),
    "skills.sh": (SKILLS, lambda tag: page_status(fetch(SKILLS), tag)),
    "skills.sh search": ("https://www.skills.sh/?q=ai-project-setup", skills_search),
    "SkillsMP": (MP, skillsmp),
}


def indexes():
    report = {}
    for name, (_, probe) in CHECKS.items():
        for attempt in range(2):
            try:
                report[name] = probe(os.environ["RELEASE_TAG"])
                break
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
                report[name] = "unverified (" + type(error).__name__ + ")"
                if not attempt:
                    time.sleep(2)
        print(name, report[name])
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print("report=" + json.dumps(report), file=output)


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
    results = report("verify", "indexes")
    for name, (link, _) in CHECKS.items():
        lines.append(f"| [{name}]({link}) | {results.get(name, 'not checked')} |")
    lines += [
        f"| [Claude Code marketplace]({ROOT}/tree/main/.claude-plugin) | {'Manifest published' if published else 'No publication confirmed'} |",
        "| [Skillboard](https://www.skillboard.lol/submit) and [FindSkills](https://findskills.co/submit/) | Review via source URL, no automated publication receipt |",
        "| [Claude Directory](https://claude.ai/directory/manage) | Portal review required, listing unverified |",
        "| [ChatGPT and Codex](https://platform.openai.com/plugins) | Publisher approval required, listing unverified |",
        "", f"[Run and artifacts]({ROOT}/actions/runs/{os.environ['GITHUB_RUN_ID']}) · [Release guide]({ROOT}/blob/main/RELEASING.md)",
        "External indexes can lag. A direct page alone does not establish keyword visibility.",
    ]
    Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    {"indexes": indexes, "summary": summary}[sys.argv[1]]()
