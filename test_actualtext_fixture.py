import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from actualtext_fixture import CASES, fixture, generate


class ActualTextFixtureTest(unittest.TestCase):
    def test_encoding_and_control(self):
        for name, (actual, shown, marked) in CASES.items():
            with self.subTest(name=name):
                pdf = fixture(actual, shown, marked)
                self.assertEqual(b'/ActualText' in pdf, marked)
                self.assertIn(b'(' + shown.encode('ascii') + b') Tj', pdf)
                if marked:
                    encoded = (b'\xfe\xff' + actual.encode('utf-16-be')).hex().upper().encode()
                    self.assertIn(b'/ActualText <' + encoded + b'>', pdf)
                start = int(pdf.split(b'startxref\n')[1].splitlines()[0])
                self.assertEqual(pdf[start:start+4], b'xref')
                for i, entry in enumerate(pdf[start:].splitlines()[3:8], 1):
                    offset = int(entry[:10])
                    self.assertTrue(pdf[offset:].startswith(f'{i} 0 obj'.encode()))

    def test_reproducible_and_expected(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/'a', Path(tmp)/'b'
            generate(a); generate(b)
            self.assertEqual(json.loads((a/'expected.json').read_text()),
                             {name: case[0] for name,case in CASES.items()})
            for f in a.iterdir():
                self.assertEqual(f.read_bytes(), (b/f.name).read_bytes())

    @unittest.skipUnless(shutil.which('pdftotext'), 'Poppler pdftotext not installed')
    def test_reference_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            generate(root)
            for name, (expected, _, _) in CASES.items():
                with self.subTest(name=name):
                    actual = subprocess.check_output(
                        ['pdftotext', str(root/f'{name}.pdf'), '-'],
                        text=True, encoding='utf-8').strip()
                    self.assertEqual(actual, expected)

if __name__ == '__main__':
    unittest.main()
