"""Offline tests for directory reports. Never send install events."""

from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import status


class DirectoryTests(unittest.TestCase):
    @patch.object(status, "STATUS_RESPONSE_BYTES", 4)
    def test_fetch_detects_overflow_before_decoding(self):
        with patch.object(status, "urlopen", return_value=BytesIO("éé".encode("utf-8"))):
            self.assertEqual(status.fetch(status.SKILLS), "éé")
        with patch.object(status, "urlopen", return_value=BytesIO(b"abcd\xff")):
            with self.assertRaisesRegex(status.ResponseTooLarge, "response exceeds 4 bytes"):
                status.fetch(status.SKILLS)

    def test_index_report_identifies_response_overflow(self):
        link = status.SKILLS
        probe = lambda tag: status.fetch(link)
        with TemporaryDirectory() as directory:
            result = Path(directory) / "summary.md"
            with patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(result), "RELEASE_TAG": "v1.0.0"}), \
                    patch.object(status, "CHECKS", {"Example": (link, probe)}), \
                    patch.object(status, "STATUS_RESPONSE_BYTES", 4), patch.object(status.time, "sleep"), \
                    patch.object(status, "urlopen", side_effect=[BytesIO(b"abcde"), BytesIO(b"abcde")]):
                status.indexes(followup=True)
            self.assertIn("unverified (response exceeds 4 bytes)", result.read_text(encoding="utf-8"))

    def test_incomplete_search_is_not_a_negative_result(self):
        response = {"items": [], "incomplete_results": True}
        with patch.object(status, "gh_query", side_effect=[[], response]):
            self.assertIn("visibility unknown", status.github("v1.0.0"))
        response["items"] = [{"full_name": status.REPO}]
        with patch.object(status, "gh_query", return_value=response):
            self.assertEqual(status.github_repository("v1.0.0"), "indexed")

    def test_rate_limit_stops_fallback_without_echoing_response(self):
        failure = subprocess.CalledProcessError(1, "gh", stderr="private error (HTTP 429)")
        with patch.object(status, "gh_query", side_effect=failure) as query:
            self.assertEqual(status.github("v1.0.0"), "CLI unavailable (HTTP 429)")
            self.assertEqual(query.call_count, 1)

    def test_skill_match_requires_the_repository_and_path(self):
        row = {"repo": status.REPO + "-other", "path": status.SKILL + "/SKILL.md"}
        response = {"items": [], "incomplete_results": False}
        with patch.object(status, "gh_query", side_effect=[[row], response]):
            self.assertIn("no CLI match", status.github("v1.0.0"))
        row["repo"] = status.REPO
        with patch.object(status, "gh_query", return_value=[row]):
            self.assertTrue(status.github("v1.0.0").startswith("indexed"))

    def test_same_name_in_another_directory_account_does_not_match(self):
        for owner, expected in [("someone-else", False), ("berkayceylan", True)]:
            card = f'<a href="/skills/{status.SKILL}" data-author="{owner}">'
            with patch.object(status, "fetch", return_value=card):
                self.assertEqual(status.findskills("v1.0.0").startswith("listed"), expected)
            page = f'<a href="/skills/{owner}/{status.SKILL}/skill">Skill</a> 1 result found'
            with patch.object(status, "fetch", return_value=page):
                self.assertEqual("repository listed" in status.skillboard("v1.0.0"), expected)
            row = {"name": status.SKILL, "githubUrl": f"https://github.com/{owner}/{status.SKILL}"}
            with patch.object(status, "fetch", return_value=json.dumps({"data": {"skills": [row]}})):
                self.assertEqual(status.skillsmp("v1.0.0").startswith("indexed"), expected)

    def test_page_and_embedded_scripts_do_not_prove_indexed_version(self):
        page = f'<a href="{status.ROOT}">GitHub</a><script>AI Project Setup · v1.0.0</script>'
        self.assertIn("version unavailable", status.page_status(page, "v1.0.0"))
        page += "<aside>AI Project Setup · v1.0.1</aside>"
        self.assertIn("version unavailable", status.page_status(page, "v1.0.1"))
        page += "<h2>AI Project Setup · v1.0.0</h2>"
        self.assertEqual(status.page_status(page, "v1.0.0"), "heading shows v1.0.0")
        self.assertIn("still shows", status.page_status(page, "v1.0.1"))

    def test_partial_pages_are_not_negative_results(self):
        response = {"items": [], "total_count": 1, "incomplete_results": False}
        self.assertIn("unknown", status.search_result(response, "path", "SKILL.md"))
        row = {"name": status.SKILL, "githubUrl": status.ROOT, "skillUrl": "https://skillsmp.com/detail"}
        data = {"skills": [], "pagination": {"hasNext": True}}
        with patch.object(status, "fetch", return_value=json.dumps({"data": data})):
            self.assertIn("unknown", status.skillsmp("v1.0.0"))
        data["skills"].append(row)
        with patch.object(status, "fetch", return_value=json.dumps({"data": data})) as fetch:
            self.assertEqual(status.skillsmp("v1.0.0"), "indexed, version unconfirmed")
            fetch.assert_called_once()

    def test_rate_limits_never_trigger_an_immediate_retry(self):
        blocked = subprocess.CalledProcessError(1, "gh", stderr="private API rate limit exceeded (HTTP 403)")
        with patch.object(status, "gh_query", side_effect=blocked) as query:
            self.assertEqual(status.github("v1.0.0"), "CLI unavailable (rate limited)")
            query.assert_called_once()
        with TemporaryDirectory() as directory:
            dest = Path(directory) / "summary"
            with patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(dest), "RELEASE_TAG": "v1.0.0"}), \
                    patch.object(status, "CHECKS", {"SkillsMP": (status.MP, status.skillsmp)}), \
                    patch.object(status, "fetch", side_effect=HTTPError(status.MP, 429, "private", {}, None)) as fetch:
                status.indexes(followup=True)
            fetch.assert_called_once()
            self.assertIn("unverified (HTTP 429)", dest.read_text(encoding="utf-8"))

    def test_directory_snapshots_must_match_every_tagged_file(self):
        # Generate the expected object IDs using Git, including a multibyte character.
        source = '---\nmetadata:\n  version: "1.2.0"\n---\n# Setup · Test\n'
        def blob(text):
            return subprocess.check_output(["git", "hash-object", "--stdin"], input=text.encode()).decode().strip()
        tree = {"truncated": False, "tree": [
            {"type": "blob", "path": status.SKILL + "/SKILL.md", "sha": blob(source)},
            {"type": "blob", "path": status.SKILL + "/LICENSE", "sha": blob("Terms")},
            {"type": "blob", "path": "README.md", "sha": blob("Read me")}]}
        status.tagged_files.cache_clear()
        self.addCleanup(status.tagged_files.cache_clear)
        with patch.object(status, "gh_query", return_value=tree) as git:
            data = {"repositoryUrl": status.ROOT, "githubPath": status.SKILL + "/SKILL.md",
                    "isActive": True, "skillMd": source, "skillFiles": []}
            with patch.object(status, "fetch", return_value=json.dumps({"data": data})):
                self.assertEqual(status.agentskill("v1.2.0"), "v1.2.0 · 1/2 files match · 1 missing")
            files = [{"path": "SKILL.md", "contents": source}, {"path": "LICENSE", "contents": "Terms"}]
            with patch.object(status, "fetch", return_value=json.dumps({"files": files})):
                self.assertEqual(status.skills_download("v1.2.0"), "verified v1.2.0 · all 2 files match")
            git.assert_called_once_with("api", "repos/" + status.REPO + "/git/trees/v1.2.0?recursive=1")
            files[0]["contents"] = source.replace("1.2.0", "1.1.0")
            files.append({"path": "extra", "contents": "extra"})
            self.assertEqual(status.snapshot_status("v1.2.0", files, "contents"),
                             "v1.1.0 · 1/2 files match · 1 changed · 1 extra")
            self.assertIn("duplicate", status.snapshot_status("v1.2.0", files + files, "contents"))

    def test_a_truncated_reference_cannot_verify_a_download(self):
        status.tagged_files.cache_clear()
        self.addCleanup(status.tagged_files.cache_clear)
        tree = {"truncated": True, "tree": [{"type": "blob", "path": status.SKILL + "/SKILL.md", "sha": "x"}]}
        with patch.object(status, "gh_query", return_value=tree):
            row = {"path": "SKILL.md", "contents": '# Text\n  version: "1.2.0"'}
            result = status.snapshot_status("v1.2.0", [row], "contents")
        self.assertIn("version unavailable", result)
        self.assertIn("comparison unavailable", result)
