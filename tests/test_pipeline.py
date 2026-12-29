import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from build import summarize  # noqa: E402
from validate import validate  # noqa: E402

HEADER = "run_id,stage,status,duration_seconds,version\n"
ROW = "RUN-0001,processing,pending,41,Version 1\n"


class DataTests(unittest.TestCase):
    """Gate on the project's current data file."""

    def test_current_data_is_valid(self):
        text = (ROOT / "data" / "pipeline-runs.csv").read_text(encoding="utf-8")
        count, errors = validate(text)
        self.assertEqual(errors, [])
        self.assertGreater(count, 0)


class RuleTests(unittest.TestCase):
    def test_empty_input_rejected(self):
        self.assertEqual(validate("")[1], ["input is empty"])

    def test_header_only_rejected(self):
        self.assertTrue(validate(HEADER)[1])

    def test_missing_value_rejected(self):
        self.assertTrue(validate(HEADER + ROW.replace(",41,", ",,"))[1])

    def test_negative_duration_rejected(self):
        self.assertTrue(validate(HEADER + ROW.replace(",41,", ",-5,"))[1])

    def test_duplicate_run_id_rejected(self):
        self.assertTrue(validate(HEADER + ROW + ROW)[1])

    def test_summary(self):
        result = summarize(HEADER + ROW + ROW.replace("0001", "0002"))
        self.assertEqual(result["records"], 2)
        self.assertEqual(result["total_duration_seconds"], 82)
        self.assertEqual(result["by_status"], {"pending": 2})


if __name__ == "__main__":
    unittest.main()
