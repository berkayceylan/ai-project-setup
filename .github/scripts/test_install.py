"""Offline checks for public ZIP verification against the tested candidate."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch

import install


class PublicZipTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.candidate = Path(temp.name) / "candidate.zip"
        self.candidate.write_bytes(b"abcdefg")
        self.download = Path(temp.name) / "public.zip"

    @patch.object(install, "TRANSFER_CHUNK", 3)
    def test_public_zip_reads_in_chunks_and_checks_for_end_of_response(self):
        with BytesIO(b"abcdefg") as response:
            response.read = Mock(wraps=response.read)
            with patch.object(install, "urlopen", return_value=response):
                install.download_verified(self.candidate, self.download)
            self.assertEqual(response.read.call_args_list, [call(3), call(3), call(1), call(1)])
        self.assertEqual(self.download.read_bytes(), self.candidate.read_bytes())

    @patch.object(install, "TRANSFER_CHUNK", 3)
    def test_public_zip_rejects_short_oversize_and_altered_responses(self):
        for data, expected in ((b"abcdef", "smaller"), (b"abcdefghijk", "larger"),
                               (b"1234567", "digest differs")):
            with self.subTest(expected=expected), BytesIO(data) as response:
                response.read = Mock(wraps=response.read)
                with patch.object(install, "urlopen", return_value=response):
                    with self.assertRaisesRegex(ValueError, expected):
                        install.download_verified(self.candidate, self.download)
                self.assertLessEqual(sum(argument.args[0] for argument in response.read.call_args_list), 8)
