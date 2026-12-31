import json
from pathlib import Path
import subprocess
import sys
import unittest
from ocr_size_audit import audit


class GeometryTests(unittest.TestCase):
    def test_synthetic_rows(self):
        path = Path(__file__).with_name("ocr-size-fixtures") / "cases.jsonl"
        for line in path.read_text().splitlines():
            case = json.loads(line)
            with self.subTest(case=case["id"]):
                keys = ("width_mm", "height_mm", "render_dpi", "detector_max_side_px",
                        "text_mm", "min_text_px", "source_max_side_px")
                result = audit(**{key: case[key] for key in keys})
                self.assertAlmostEqual(result["effective_dpi"], case["expected_dpi"], places=5)
                self.assertAlmostEqual(result["estimated_text_px"], case["expected_text_px"], places=5)
                self.assertEqual(result["review"], case["expected_review"])
                self.assertEqual(result["limited_by"], [case["expected_limit"]])

    def test_rotated_and_errors(self):
        one = audit(841, 1189, 216, 2000)
        other = audit(1189, 841, 216, 2000)
        self.assertEqual(one["effective_dpi"], other["effective_dpi"])
        for bad in (0, -1, float("nan"), float("inf"), True):
            with self.assertRaises(ValueError):
                audit(841, 1189, 216, bad)
            with self.assertRaises(ValueError):
                audit(841, 1189, 216, 2000, source_max_side_px=bad)

    def test_cli(self):
        script = Path(__file__).with_name("ocr_size_audit.py")
        args = [sys.executable, str(script), "--sheet", "841", "1189",
                "--render-dpi", "216", "--detector-max-side-px"]
        result = subprocess.run(args + ["2000"], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(json.loads(result.stdout)["pages"][0]["review"])
        result = subprocess.run(args + ["-5"], text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
