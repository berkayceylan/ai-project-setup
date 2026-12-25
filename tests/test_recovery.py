"""Simulate a late filesystem failure without depending on process privileges."""

from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ai-project-setup/scripts"))
try:
    import scaffold
finally:
    sys.path.pop(0)


class RecoveryTests(unittest.TestCase):
    def test_failed_creation_keeps_other_writers_and_allows_clean_retry(self):
        for concurrent in (False, True):
            with self.subTest(concurrent=concurrent), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                documents = {path: "Original" for path in scaffold.DESTINATIONS}
                first = root / "docs/ai/PROJECT.md"
                original_open = Path.open

                def fail_late(path, mode="r", *args, **kwargs):
                    if path.name == "AGENTS.md" and mode == "xb":
                        if concurrent:
                            first.write_text("Another writer", encoding="utf-8")
                        raise PermissionError("test failure")
                    return original_open(path, mode, *args, **kwargs)

                with patch.object(Path, "open", fail_late), self.assertRaises(PermissionError):
                    scaffold.create_documents(root, documents)

                if concurrent:
                    self.assertEqual(list(root.rglob("*.md")), [first])
                    self.assertEqual(first.read_text(encoding="utf-8"), "Another writer")
                else:
                    self.assertEqual(list(root.rglob("*.md")), [])
                    scaffold.create_documents(root, documents)
                    self.assertEqual(len(list(root.rglob("*.md"))), len(documents))
