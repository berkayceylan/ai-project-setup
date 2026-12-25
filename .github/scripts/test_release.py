"""Offline checks for explicit release targets and candidate retries."""

from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import release


class ReleaseVersionTests(unittest.TestCase):
    def test_existing_bumps_and_rollback(self):
        for level, expected in (("patch", "1.3.1"), ("minor", "1.4.0"), ("major", "2.0.0")):
            with self.subTest(level=level):
                self.assertEqual(release.release_version("1.3.0", level, "", ""), expected)
                self.assertEqual(release.release_version("1.3.0", level, "v1.2.0", ""), "1.3.1")

    def test_explicit_target_uses_numeric_version_order(self):
        self.assertEqual(release.release_version("1.9.9", "patch", "", "v1.10.0"), "1.10.0")
        self.assertEqual(release.release_version("1.3.0", "major", "", "v1.8.0"), "1.8.0")

    def test_rejects_noncanonical_targets(self):
        for target in ("1.8.0", "v1.08.0", "v1.8", "v1.8.0-beta.1", "v1.8.0+build", "v1.8.0\n", "v1.8.1٢"):
            with self.subTest(target=target), self.assertRaisesRegex(SystemExit, "stable vX.Y.Z target"):
                release.release_version("1.3.0", "patch", "", target)

    def test_rejects_older_or_equal_targets_and_rollback_conflict(self):
        for target in ("v0.10.9", "v1.2.99", "v1.3.0"):
            with self.subTest(target=target), self.assertRaisesRegex(SystemExit, "newer than v1.3.0"):
                release.release_version("1.3.0", "patch", "", target)
        with self.assertRaisesRegex(SystemExit, "either a target version or a rollback"):
            release.release_version("1.3.0", "patch", "v1.2.0", "v1.8.0")


class ReleaseCandidateTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        checkout = root / "checkout"
        checkout.mkdir()
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(checkout)
        self.out = root / "candidate"
        self.output = root / "output"
        paths = patch.multiple(release, OUT=self.out, ARCHIVE=self.out / "ai-project-setup.zip",
                               BUNDLE=self.out / "candidate.bundle")
        paths.start()
        self.addCleanup(paths.stop)
        env = patch.dict(os.environ, {"GITHUB_OUTPUT": str(self.output)})
        env.start()
        self.addCleanup(env.stop)

        release.git("init", "-q")
        release.git("config", "user.name", "Release Test")
        release.git("config", "user.email", "release@example.invalid")
        files = {
            release.ENTRY: '---\nmetadata:\n  version: "1.3.0"\n---\n\n# AI Project Setup · v1.3.0\n',
            release.CLAUDE: '{"version": "1.3.0"}\n',
            release.PLUGIN: json.dumps({"version": "1.3.0", "extensions": {"com.openai": {"interface": {
                "composerIcon": "./assets/icon.svg", "logo": "./assets/icon.svg"}}}}),
            Path(".github/icon.svg"): "Test icon\n",
            Path("CHANGELOG.md"): "# Changelog\n\n## v1.3.0\n\n- Previous release\n",
            Path("LICENSE"): "Test license\n",
            release.SKILL / "LICENSE": "Test license\n",
            Path("PRIVACY.md"): "Test privacy policy\n",
            Path("README.md"): "Test readme\n",
        }
        for path, content in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        release.git("add", ".")
        release.git("commit", "-qm", "Release v1.3.0")
        release.git("tag", "v1.3.0")
        release.git("commit", "--allow-empty", "-qm", "Add milestone one")
        release.git("commit", "--allow-empty", "-qm", "Add milestone two")
        self.base = release.git("rev-parse", "HEAD")

    def test_invalid_target_does_not_prepare_artifacts(self):
        with self.assertRaisesRegex(SystemExit, "newer than v1.3.0"):
            release.prepare("patch", "", "v1.3.0")
        self.assertFalse(self.out.exists())
        self.assertEqual(release.git("status", "--porcelain"), "")

    def test_target_candidate_includes_all_milestones_and_rebuilds_identically(self):
        for attempt in range(2):
            with redirect_stdout(StringIO()):
                release.prepare("patch", "", "v1.8.0")
            result = dict(line.split("=", 1) for line in self.output.read_text().splitlines())
            artifacts = {path.name: path.read_bytes() for path in self.out.iterdir() if path != release.BUNDLE}
            if attempt == 0:
                first_result, first_artifacts = result, artifacts
                release.git("reset", "--hard", self.base)
                self.out.rename(self.out.with_name("first-candidate"))
                self.output.unlink()
        self.assertEqual(result, first_result)
        self.assertEqual(artifacts, first_artifacts)
        self.assertEqual(result["tag"], "v1.8.0")
        self.assertEqual(release.git("rev-parse", result["sha"] + "^"), self.base)
        self.assertEqual(release.git("tag", "--list"), "v1.3.0")
        self.assertEqual(release.version(), "1.8.0")
        for manifest in (release.CLAUDE, release.PLUGIN):
            self.assertEqual(release.json_file(manifest)["version"], "1.8.0")
        changelog = Path("CHANGELOG.md").read_text(encoding="utf-8")
        notes = artifacts["notes.md"].decode()
        for entry in (changelog, notes):
            self.assertIn("## v1.8.0", entry)
            self.assertIn("- Add milestone one", entry)
            self.assertIn("- Add milestone two", entry)
            self.assertIn("/compare/v1.3.0...v1.8.0", entry)
        self.assertIn("## v1.3.0", changelog)
        self.assertEqual(artifacts["ai-project-setup.zip"], artifacts["ai-project-setup-v1.8.0.zip"])
