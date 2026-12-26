"""Exercise project profile detection through the command-line interface."""

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from cli_support import run_cli, symlink_or_skip


SKILL = Path(__file__).resolve().parents[1] / "ai-project-setup"
SCRIPT = SKILL / "scripts" / "profiles.py"


class ProfilesTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.workspace = Path(temporary.name)
        self.root = self.workspace / "project"
        self.root.mkdir()

    def put(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def run_profiles(self, *args, check=True, env=None):
        return run_cli(
            [sys.executable, str(SCRIPT), str(self.root), *args],
            text=True,
            capture_output=True,
            check=check,
            env=env,
        )

    def profiles(self, *args, env=None):
        return json.loads(self.run_profiles(*args, env=env).stdout)["profiles"]

    def test_composes_profiles_for_a_mixed_project(self):
        self.put("project.godot", "config_version=5\n")
        self.put("package.json", '{"dependencies": {"three": "^0.170.0"}}')
        self.put("src-tauri/tauri.conf.json", "{}")

        profiles = {profile["name"]: profile for profile in self.profiles()}
        expected = {"game-development", "web-development", "rust-desktop"}
        self.assertLessEqual(expected, profiles.keys())
        for name in expected:
            with self.subTest(profile=name):
                profile = profiles[name]
                self.assertTrue(profile["evidence"])
                guide = Path(profile["guide"])
                self.assertFalse(guide.is_absolute())
                self.assertTrue((SKILL / guide).is_file())
                self.assertTrue(profile["queries"])
                self.assertIsInstance(profile["tools"], dict)
                self.assertLessEqual(set(profile["tools"].values()), {"detected", "missing"})

    def test_cargo_manifest_alone_does_not_imply_rust_desktop(self):
        self.put("Cargo.toml", '[package]\nname = "example"\nversion = "0.1.0"\n')

        self.assertNotIn("rust-desktop", [profile["name"] for profile in self.profiles()])

    def test_manual_only_excludes_automatic_profiles_and_deduplicates_names(self):
        self.put("project.godot", "config_version=5\n")

        profiles = self.profiles(
            "--only", "--profile", "video-production", "--profile", "mobile-development",
            "--profile", "video-production",
        )
        self.assertCountEqual(
            [profile["name"] for profile in profiles],
            ["video-production", "mobile-development"],
        )

    def test_manual_selection_adds_to_automatic_profiles(self):
        self.put("project.godot", "config_version=5\n")

        profiles = self.profiles("--profile", "video-production")
        self.assertCountEqual(
            [profile["name"] for profile in profiles], ["game-development", "video-production"]
        )

    def test_rejects_unknown_manual_profile(self):
        result = self.run_profiles("--profile", "unknown-profile", check=False)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown-profile", result.stderr)

    def test_invalid_manifest_is_reported_without_hiding_other_profiles(self):
        self.put("package.json", "{ broken json")
        self.put("project.godot", "config_version=5\n")

        output = json.loads(self.run_profiles().stdout)
        self.assertIn("game-development", [profile["name"] for profile in output["profiles"]])
        self.assertIsInstance(output["warnings"], list)
        self.assertIn("package.json", json.dumps(output["warnings"]))

    def test_ignores_symlinked_manifests_and_vendor_directories(self):
        external = self.workspace / "external"
        external.mkdir()
        (external / "package.json").write_text('{"dependencies": {"three": "*"}}', encoding="utf-8")
        (external / "tauri.conf.json").write_text("{}", encoding="utf-8")
        symlink_or_skip(self.root / "package.json", external / "package.json")
        symlink_or_skip(self.root / "src-tauri", external, target_is_directory=True)
        self.put("node_modules/example/project.godot", "config_version=5\n")

        self.assertEqual(self.profiles(), [])
        self.assertEqual(self.profiles("--deep"), [])

    def test_deep_profile_scan_reads_larger_manifests_and_nested_apps(self):
        manifest = '{"dependencies":{"vite":"*"}}'
        self.put("package.json", manifest.ljust(512_001))
        self.put("worktrees/feature/app/src/project.godot", "config_version=5\n")
        self.put("private/clip.blend", "")
        self.put(".secret/ProjectSettings.asset", "")
        normal = json.loads(self.run_profiles().stdout)
        self.assertEqual(normal["profiles"], [])
        self.assertIn("manifest exceeds 512,000 bytes", " ".join(normal["warnings"]))
        deep = json.loads(self.run_profiles("--deep").stdout)
        self.assertCountEqual([row["name"] for row in deep["profiles"]],
                              ["game-development", "web-development"])
        self.assertNotIn(".secret", json.dumps(deep))
        self.assertNotIn("private", json.dumps(deep))
        self.assertFalse(deep["warnings"])

    def test_manifest_exact_limit_is_inclusive_and_deep_scan_remains_bounded(self):
        manifest = '{"dependencies":{"vite":"*"}}'
        for limit, args in ((512_000, ()), (2_048_000, ("--deep",))):
            with self.subTest(limit=limit):
                self.put("package.json", manifest.ljust(limit))
                self.assertEqual([row["name"] for row in self.profiles(*args)], ["web-development"])
                self.put("package.json", manifest.ljust(limit + 1))
                output = json.loads(self.run_profiles(*args).stdout)
                self.assertEqual(output["profiles"], [])
                self.assertIn(f"manifest exceeds {limit:,} bytes", " ".join(output["warnings"]))

    def test_deep_rejects_manual_only_mode(self):
        result = self.run_profiles("--only", "--deep", check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--deep requires automatic detection", result.stderr)

    def test_detects_python_and_flutter_dependencies(self):
        self.put("requirements.txt", "torch>=2.0\nffmpeg-python==0.2.0\n")
        self.put("pubspec.yaml", "name: example\ndependencies:\n  flutter:\n    sdk: flutter\n")

        names = {profile["name"] for profile in self.profiles()}
        self.assertLessEqual({"machine-learning", "video-production", "mobile-development"}, names)

    def test_native_android_and_blender_signals(self):
        self.put("app/src/main/AndroidManifest.xml", "<manifest/>")
        self.put("clip.blend", "")
        self.assertCountEqual([row["name"] for row in self.profiles()],
                              ["mobile-development", "video-production"])

    def test_scaffold_records_only_confirmed_profiles(self):
        self.put("project.godot", "")
        result = run_cli(
            [sys.executable, str(SKILL / "scripts/scaffold.py"), str(self.root),
             "--goal", "Build the editor", "--profile", "web-development",
             "--profile", "rust-desktop", "--write"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        project = (self.root / "docs/ai/PROJECT.md").read_text(encoding="utf-8")
        self.assertIn("web-development", project)
        self.assertIn("rust-desktop", project)
        self.assertNotIn("game-development", project)

    def test_tool_status_comes_from_path_without_running_the_tool(self):
        bin_path = self.workspace / "bin"
        bin_path.mkdir()
        executable = bin_path / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
        executable.write_text("This file is intentionally not a runnable program.\n", encoding="utf-8")
        env = {**os.environ, "PATH": str(bin_path)}
        if os.name == "nt":
            env["PATHEXT"] = ".EXE"
        else:
            executable.chmod(0o755)

        profile, = self.profiles("--only", "--profile", "video-production", env=env)
        self.assertEqual(profile["tools"].get("ffmpeg"), "detected")

        executable.unlink()
        profile, = self.profiles("--only", "--profile", "video-production", env=env)
        self.assertEqual(profile["tools"].get("ffmpeg"), "missing")


if __name__ == "__main__":
    unittest.main()
