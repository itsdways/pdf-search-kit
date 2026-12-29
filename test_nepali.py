import unittest
from nepali import DOCUMENTS, QUERIES, distance, normal, score


def ground_truth():
    return {name: {"text": "\n".join(lines)} for name, lines in COMPONENTS.items()}


COMPONENTS = dict(DOCUMENTS, **{"nepali-scan-soft": DOCUMENTS["nepali-scan"]})


class NepaliSmokeTest(unittest.TestCase):
    def test_nfc_and_whitespace(self):
        self.assertEqual(normal("  Cafe\u0301\r\nपोखरा\t"), "Café पोखरा")
        self.assertNotEqual(normal("१२३"), normal("123"))

    def test_codepoint_edits_count_devanagari_marks(self):
        self.assertEqual(distance("कि", "क"), 1)
        self.assertEqual(distance("क्रमाङ्क", "क्रमाङ्क"), 0)
        self.assertEqual(distance("", "पोखरा"), len("पोखरा"))

    def test_ground_truth_has_eight_query_matches(self):
        pages = ground_truth()
        result = score({"pages": pages, "queries": QUERIES}, {k: v["text"] for k, v in pages.items()})
        self.assertEqual(result["passed_queries"], 8)
        self.assertEqual(result["aggregate_cer"], 0)

    def test_false_digit_hit_is_detected(self):
        pages = ground_truth()
        texts = {key: value["text"] for key, value in pages.items()}
        texts["nepali-native"] = texts["nepali-native"].replace("१२३", "१२९")
        result = score({"pages": pages, "queries": QUERIES}, texts)
        self.assertEqual(result["passed_queries"], 6)
        self.assertEqual(result["pages"]["nepali-native"]["edits"], 1)
        self.assertFalse(result["queries"]["परीक्षण क्रमाङ्क १२९"]["pass"])
