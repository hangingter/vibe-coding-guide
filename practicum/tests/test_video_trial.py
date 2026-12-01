import csv
from pathlib import Path
import unittest

from experiments.video_trial import analyze


class VideoTrialTests(unittest.TestCase):
    def setUp(self):
        fixture = Path(__file__).resolve().parents[1] / "experiments/synthetic_video_trial.csv"
        with fixture.open() as source:
            self.rows = list(csv.DictReader(source))

    def test_incomplete_pairs_do_not_hide_failed_spend(self):
        report = analyze(self.rows)
        self.assertEqual(["street-pan"], report["incomplete_inputs"])
        self.assertEqual(3, report["paired_inputs"])
        self.assertEqual(1, report["mean_storyboard_minus_direct"])
        self.assertEqual(199, report["arms"]["storyboard"]["charged"])
        self.assertEqual(99.50, report["arms"]["storyboard"]["cost_per_usable"])

    def test_missing_failed_trial_is_not_silently_ignored(self):
        with self.assertRaisesRegex(ValueError, "every input"):
            analyze([row for row in self.rows if row["outcome"] != "failed"])


if __name__ == "__main__":
    unittest.main()
