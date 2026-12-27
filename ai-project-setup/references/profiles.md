# Compose project profiles

Run [profile discovery](../scripts/profiles.py) in a target project during setup or when the stack changes. The default scans the root, common application directories and direct children of apps and packages. It reads manifests up to 512,000 bytes and checks whether executables are present on PATH. For additional evidence use `--deep` to examine up to 10,000 entries through eight directory levels and read manifests up to 2,048,000 bytes. Both modes skip linked, hidden, private and common build paths. These checks are local and read-only. Run the helper at a nested application root if a bounded scan leaves a gap.

```sh
python3 "$SKILL_DIR/scripts/profiles.py" "$PROJECT_ROOT"
python3 "$SKILL_DIR/scripts/profiles.py" "$PROJECT_ROOT" --deep
python3 "$SKILL_DIR/scripts/profiles.py" "$PROJECT_ROOT" --only --profile rust-desktop --profile web-development
```

Treat matches as hypotheses. Resolve ambiguous signals against the brief, entry points and supported platforms. For example, an Xcode project could target macOS. In an empty directory use confirmed choices from the brief even when discovery found no manifests. A profile suggests checks and grants no scope. Use repeated `--profile` to add choices and `--only` to drop all automatic matches. Unknown stacks use the general setup.

Open only matching guides. Compose [Rust desktop](profiles/rust-desktop.md), [game development](profiles/game-development.md), [video production](profiles/video-production.md), [web development](profiles/web-development.md), [mobile development](profiles/mobile-development.md) or [machine learning](profiles/machine-learning.md). Prioritize the owner's actual milestone. Combine overlapping probes and reconcile shared dependencies once.

For [non-code work](profiles/non-code.md), match the brief and the records that drive decisions. The six additional profiles cover research, document management, personal knowledge, career management, content production and business operations. An explicit selection adds relevant checks and approval gates. It does not imply any software requirement. Mixed projects can combine both kinds of profile.

Use the proposed public search terms with [tool discovery](tool-checks.md) in online modes. Narrow them to the actual framework. A missing executable may be a desktop app or a project-local dependency. Confirm the relevant operation before reporting it available. Mark others as unnecessary or unverified. Leave no network traffic in offline mode.

Pass only the confirmed names to the scaffold via repeated `--profile`. Record relevant local checks, ownership and decisions in the project itself so future agents need no access to the profile library. When new evidence contradicts an existing profile, report the discrepancy before updating the map.
