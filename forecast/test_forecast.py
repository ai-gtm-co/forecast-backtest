from copy import deepcopy
import json
import unittest

from forecast.cohorts import generate, records, separation
from forecast.evaluate import calibration, improvement, interval, load_frozen, score_rows, summarize
from forecast.freeze import HERE


class Chronology(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rule, cls.blocks = load_frozen()
        cls.inputs, cls.outcomes = generate("evaluate")
        cls.test_rows = records("evaluate", cls.inputs, cls.outcomes)

    def test_earlier_and_later_snapshots_must_not_change_scores(self):
        cuts = {(row["cut"], row["deal"]) for row in self.test_rows}
        altered = [(deal, stamp, due, stage, str(1-int(flag))) if (stamp, deal) not in cuts
                   else (deal, stamp, due, stage, flag)
                   for deal, stamp, due, stage, flag in reversed(self.inputs)]
        self.assertEqual(self.test_rows, records("evaluate", altered, self.outcomes[::-1]))

    def test_missing_or_duplicated_outcomes_and_crossed_blocks_are_rejected(self):
        for obs, labels in [(self.inputs, self.outcomes[:-1]),
                            (self.inputs, self.outcomes+[self.outcomes[0]]),
                            (self.inputs[1:], self.outcomes), (self.inputs+[self.inputs[0]], self.outcomes),
                            (self.inputs, [(self.outcomes[0][0], "2025-01-01", "won"), *self.outcomes[1:]])]:
            with self.assertRaises(ValueError):
                records("evaluate", obs, labels)
        with self.assertRaises(ValueError):
            separation([self.test_rows, self.blocks[0]])
        with self.assertRaises(ValueError):
            separation([self.blocks[0], [{**self.test_rows[0], "deal": self.blocks[0][0]["deal"]}]])

    def test_test_labels_do_not_change_the_predictions(self):
        later = deepcopy(self.test_rows)
        for row in later:
            row["state"], row["y"] = "open", 0
        expected = score_rows(self.test_rows, self.rule)
        for a, b in zip(expected, score_rows(later, self.rule), strict=True):
            for key in ["stage", "selected"]:
                self.assertEqual(a[key], b[key])
        self.assertEqual(sum(r["outcome"] == "open" for r in expected), 78)
        self.assertTrue(all(r["on_time_win"] == 0 for r in expected if r["outcome"] == "open"))

    def test_exact_calibration_boundaries_and_zero_loss_denominator(self):
        rows = [{"p": p, "on_time_win": int(p == 1)} for p in [0, .2, .4, .6, .8, 1]]
        bins = calibration(rows, "p", 5)
        self.assertEqual([b["n"] for b in bins], [1, 1, 1, 1, 2])
        self.assertIsNone(calibration(rows[:1], "p", 5)[1]["observed_rate"])
        self.assertIsNone(improvement(0, 0))
        self.assertEqual(interval([0.25] * 7, 200, 42), [0.25, 0.25])
        sample = score_rows(self.test_rows[:3], self.rule)
        with self.assertRaises(ValueError):
            summarize(sample + sample[:1], self.rule, 33)

    def test_decision_reverses_without_retuning(self):
        saved = json.loads((HERE / "observed/summary.json").read_text("utf8"))
        self.assertEqual(self.rule["weight"], 1.0)
        self.assertLess(saved["windows"]["early"]["paired_95"][1], 0)
        self.assertGreater(saved["windows"]["late"]["paired_95"][0], 0)
        self.assertTrue(saved["window_reversal"])
        self.assertEqual(saved["policy"], "RETAIN_STAGE")
