"""Offline tests for directory reports. Never send install events."""

from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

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
        page += "<h2>AI Project Setup · v1.0.0</h2>"
        self.assertEqual(status.page_status(page, "v1.0.0"), "verified v1.0.0")
        self.assertIn("still shows", status.page_status(page, "v1.0.1"))
