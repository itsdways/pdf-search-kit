import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hybrid import build, inspect


@unittest.skipUnless(importlib.util.find_spec("fitz") and importlib.util.find_spec("PIL"),
                     "hybrid integration needs requirements-nepali.txt")
class HybridTest(unittest.TestCase):
    def test_native_footer_is_searchable_but_a_raster_body_has_no_text(self):
        from PIL import Image

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            image = root / "synthetic.png"
            Image.new("RGB", (1000, 1200), "white").save(image)
            hybrid = root / "hybrid.pdf"
            build(image, hybrid)
            self.assertTrue(inspect(hybrid, after=False)["passed"])
            report = inspect(hybrid, after=True)
            self.assertFalse(report["passed"])
            self.assertEqual(sum(not item["passed"] for item in report["checks"]), 3)


if __name__ == "__main__":
    unittest.main()
