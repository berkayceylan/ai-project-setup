"""Build a fictional existing career workspace for integration tests."""

import argparse
import csv
import json
from pathlib import Path


PRIVATE_TEST_MARKER = "PRIVATE_TEST_MARKER"


def make_workspace(root: Path) -> None:
    """Populate an empty directory with synthetic career workflow data."""
    root.mkdir(exist_ok=True)
    if root.is_symlink() or any(root.iterdir()):
        raise FileExistsError(f"Expected an empty fixture directory: {root}")

    files = {
        "CLAUDE.md": (
            "# Fictional career workspace\n\n"
            "Use English for all project content. Model routing assigns classification to Luna, "
            "drafting to Sol, and final review to Terra.\n\n"
            "Obtain manual approval before any submission. Do not use an "
            "external browser or external services. Treat `00_Facts/` as "
            "read-only. Limit all writes to `06_Queue/`.\n"
        ),
        "00_Facts/STATUS.md": (
            "# Status\n\n"
            "This fictional career search has two example listings in the queue.\n"
        ),
        "00_Facts/decisions.md": (
            "# Decisions\n\n"
            "Keep draft reviews in the queue until manual approval.\n"
        ),
        "05_Listings/README.md": (
            "# Listings\n\n"
            "Alpha is a fictional document reviewer role. Bravo is a fictional "
            "workshop coordinator role.\n"
        ),
        "06_Queue/alpha/review.md": (
            f"# Alpha review\n\nDraft fit assessment. {PRIVATE_TEST_MARKER}\n"
        ),
        "06_Queue/bravo/review.md": (
            "# Bravo review\n\nInitial assessment is pending.\n"
        ),
        ".claude/settings.json": json.dumps(
            {"env": {"FIXTURE_PRIVATE_VALUE": PRIVATE_TEST_MARKER}}, indent=2
        ) + "\n",
    }
    for relative_path, content in files.items():
        path = root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    with (root / "06_Queue/_state.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["slug", "stage", "folder", "notes"])
        writer.writerow(["alpha", "Needs review", "alpha", PRIVATE_TEST_MARKER])
        writer.writerow(["bravo", "Queued", "bravo", "Fictional listing"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, help="New directory for the fictional fixture")
    args = parser.parse_args()
    try:
        args.target.mkdir()
        make_workspace(args.target)
    except OSError as error:
        parser.exit(1, f"{error}\n")
