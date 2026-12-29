import tempfile
import unittest
from pathlib import Path

from pypdf import PdfReader
from build import build, verify

class CorpusTest(unittest.TestCase):
    def test_reproducible_corpus_and_text_baseline(self):
        with tempfile.TemporaryDirectory() as path:
            a = Path(path) / "a"
            b = Path(path) / "b"
            for target in [a, b]:
                build(target, 2)
                verify(target)
            for filename in ("text.pdf", "scan.pdf", "answers.json"):
                self.assertEqual((a / filename).read_bytes(), (b / filename).read_bytes())
            self.assertEqual(len(PdfReader(a / "text.pdf").pages), 5)
            scan = PdfReader(a / "scan.pdf").pages[0]
            self.assertEqual(len(scan.images), 1)
            self.assertEqual(scan.extract_text(), "")
