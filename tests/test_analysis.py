"""Проверки воспроизводимости анализа исходной Unity-сессии."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.analyze import DEFAULT_INPUT, FIELDS, analyze  # noqa: E402


class TestUnityLog(unittest.TestCase):
    def test_counts(self):
        result, _ = analyze(DEFAULT_INPUT)
        self.assertEqual(result["events_total"], 123)
        self.assertEqual(result["hits"], 62)
        self.assertEqual(result["misses"], 40)
        self.assertEqual(result["moves"], 21)
        self.assertEqual(result["sessions"], 1)

    def test_reaction_metrics(self):
        result, outliers = analyze(DEFAULT_INPUT)
        self.assertEqual(result["mean_seconds"], 0.925)
        self.assertEqual(result["median_seconds"], 0.612)
        self.assertEqual(result["std_seconds_sample"], 1.369)
        self.assertEqual(len(outliers), 5)

    def test_click_accuracy(self):
        result, _ = analyze(DEFAULT_INPUT)
        self.assertAlmostEqual(result["click_accuracy_percent"], 60.784, places=3)


class TestCsvValidation(unittest.TestCase):
    def assert_rejected(self, event_type, reaction_time, error_message, **overrides):
        row = {
            "player_id": "1", "session_id": "1",
            "timestamp": "2026-11-18T14:40:00.000Z",
            "event_type": event_type, "object_id": "1",
            "x_position": "0", "y_position": "0",
            "reaction_time": reaction_time, "score": "1",
        }
        row.update(overrides)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.csv"
            with path.open("w", encoding="utf-8", newline="") as output:
                writer = csv.DictWriter(output, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerow(row)
            with self.assertRaisesRegex(ValueError, error_message):
                analyze(path)

    def test_bad_hit_reactions(self):
        bad_values = ("", "0", "-0.5", "nan", "inf", "-inf", "not-a-number")
        for value in bad_values:
            with self.subTest(value=value):
                self.assert_rejected("hit", value, r"CSV line 2: .*reaction_time")

    def test_miss_must_not_have_reaction_time(self):
        self.assert_rejected("miss", "0.5", r"CSV line 2: reaction_time")

    def test_missing_timestamp_is_rejected(self):
        self.assert_rejected("hit", "0.5", r"CSV line 2: missing", timestamp="")

    def test_unknown_event_is_rejected(self):
        self.assert_rejected("teleport", "0.5", r"CSV line 2: unexpected event_type")


if __name__ == "__main__":
    unittest.main()
