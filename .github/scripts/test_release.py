"""Offline checks for explicit release targets and candidate retries."""

from contextlib import redirect_stderr, redirect_stdout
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


class PlatformLimitTests(unittest.TestCase):
    @staticmethod
    def skill_entry(name="test", description="Test skill", body="", newline="\n"):
        return newline.join(("---", f"name: {name}", f"description: {description}", "---", body)).encode("utf-8")

    @patch.multiple(release, SKILL_NAME_CHARS=4, SKILL_DESCRIPTION_CHARS=5)
    def test_metadata_limits_count_characters(self):
        release.check_skill_instructions(self.skill_entry(description="éöüğş"))
        for name, description, field in (("tests", "Test", "name"), ("test", "éöüğşı", "description"),
                                         ("test", "", "description"), ("", "Test", "name")):
            with self.subTest(field=field), self.assertRaisesRegex(SystemExit, f"SKILL.md {field}"):
                release.check_skill_instructions(self.skill_entry(name, description))

    @patch.multiple(release, SKILL_GUIDANCE_LINES=6, ANTIGRAVITY_BODY_BYTES=7)
    def test_instruction_and_preloaded_body_warnings_use_separate_limits(self):
        exact = self.skill_entry(body="é\r\néx", newline="\r\n")
        extra_line = self.skill_entry(body="a\na\na")
        extra_byte = self.skill_entry(body="é\r\néxx", newline="\r\n")
        for data, expected in ((exact, []), (extra_line, ["7 lines"]),
                               (extra_byte, ["Antigravity", "8-byte body"])):
            with self.subTest(expected=expected), redirect_stderr(StringIO()) as output:
                release.check_skill_instructions(data)
            if expected:
                self.assertEqual(len(output.getvalue().splitlines()), 1)
                for fragment in expected:
                    self.assertIn(fragment, output.getvalue())
            else:
                self.assertEqual(output.getvalue(), "")

    @patch.multiple(release, SINGLE_READ_LINES=2, SINGLE_READ_BYTES=5)
    def test_single_read_warnings_accept_exact_limit(self):
        for data, expected in ((b"ab\ncd", ""), (b"a\nb\nc", "3 lines"), (b"ab\ncde", "6 bytes")):
            with self.subTest(data=data), redirect_stderr(StringIO()) as output:
                release.warn_single_read("instructions.md", data)
            if expected:
                self.assertIn("instructions.md may need multiple reads", output.getvalue())
                self.assertIn(expected, output.getvalue())
            else:
                self.assertEqual(output.getvalue(), "")

    @patch.multiple(release, PLUGIN_ENTRIES=2, PLUGIN_PATH_SEGMENTS=2, PLUGIN_ENTRY_BYTES=5,
                    PLUGIN_EXTRACTED_BYTES=8)
    def test_plugin_content_limits_accept_exact_count_depth_and_sizes(self):
        with TemporaryDirectory() as directory:
            a, b = Path(directory) / "a", Path(directory) / "b"
            a.write_bytes(b"abcde")
            b.write_bytes(b"abc")
            release.check_plugin_contents({"one/a": a, "one/b": b})
            with self.assertRaisesRegex(SystemExit, "exceeds 2 entries"):
                release.check_plugin_contents({"a": a, "b": b, "c": b})
            with self.assertRaisesRegex(SystemExit, "exceeds 2 path segments"):
                release.check_plugin_contents({"one/two/a": a})
            b.write_bytes(b"abcd")
            with self.assertRaisesRegex(SystemExit, "exceeds 8 extracted bytes in total"):
                release.check_plugin_contents({"a": a, "b": b})
            a.write_bytes(b"abcdef")
            with self.assertRaisesRegex(SystemExit, "entry a exceeds 5 extracted bytes"):
                release.check_plugin_contents({"a": a})

    @patch.multiple(release, PLUGIN_ZIP_BYTES=5, GITHUB_ASSET_BYTES=5)
    def test_compressed_plugin_limit_is_inclusive_and_github_asset_limit_is_exclusive(self):
        with TemporaryDirectory() as directory:
            archive = Path(directory) / "plugin.zip"
            archive.write_bytes(b"1234")
            release.check_release_asset(archive)
            archive.write_bytes(b"12345")
            release.check_plugin_zip(archive)
            with self.assertRaisesRegex(SystemExit, "must be smaller than 5 bytes"):
                release.check_release_asset(archive)
            archive.write_bytes(b"123456")
            with self.assertRaisesRegex(SystemExit, "OpenAI limit of 5 compressed bytes"):
                release.check_plugin_zip(archive)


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
            release.ENTRY: ('---\nname: ai-project-setup\ndescription: Test skill\nmetadata:\n'
                            '  version: "1.3.0"\n---\n\n# AI Project Setup · v1.3.0\n'),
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

    def test_candidate_reports_readable_instruction_warnings_only(self):
        reference = release.SKILL / "references" / "test.md"
        source = release.SKILL / "scripts" / "test.py"
        for path in (reference, source):
            path.parent.mkdir()
            path.write_text("x" * 200, encoding="utf-8")
        release.git("add", ".")
        release.git("commit", "-qm", "Add reference and source")
        with patch.object(release, "SINGLE_READ_BYTES", 190), redirect_stderr(StringIO()) as output:
            with redirect_stdout(StringIO()):
                release.prepare("patch", "")
        self.assertIn(reference.as_posix(), output.getvalue())
        self.assertNotIn(source.as_posix(), output.getvalue())
        self.assertTrue(release.ARCHIVE.is_file())

    @patch.object(release, "PLUGIN_ZIP_BYTES", 1)
    def test_candidate_fails_before_emitting_an_oversize_plugin(self):
        with self.assertRaisesRegex(SystemExit, "OpenAI limit of 1 compressed bytes"):
            release.prepare("patch", "")
        self.assertFalse(self.output.exists())
        self.assertFalse(release.BUNDLE.exists())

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
