"""Check the boundary between predictions, knowledge and maturity."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quarter_compare import compare, freeze, score


class Quarter(unittest.TestCase):
    def setUp(self):
        self.source = dict(schema="fictional-quarter/1", scope="fictional", frozen_on="2027-01-01",
                           predictions=[dict(case_id=k, observed_on="2027-01-01", percent=70,
                                             deadline="2027-02-01" if k == "B" else "2027-01-10",
                                             policy="manual-override" if k == "C" else "eligible")
                                        for k in "ABCD"])
        events = [dict(id=k, case_id=k, effective_on="2027-01-09", recorded_on="2027-01-09",
                       result="won", replaces=None) for k in "ABC"]
        events.append(dict(events[0], id="A2", recorded_on="2027-01-11", result="lost", replaces="A"))
        self.labels = dict(schema="fictional-labels/1", forecast_sha256=freeze(self.source), events=events)

    def test_cuts(self):
        result = compare(self.source, self.labels, "2027-01-10", "2027-01-11")
        before, after = result["before"], result["after"]
        self.assertEqual(before["forecast_sha256"], after["forecast_sha256"])
        self.assertEqual(result["changed_labels"], ["A"])
        self.assertEqual((before["hits"], after["hits"]), (1, 0))
        for report in (before, after):
            self.assertEqual(report["scored"], 1)
            self.assertEqual(report["outstanding"], ["B", "D"])
            self.assertEqual(report["policy_exceptions"], ["C"])
            self.assertEqual([r["hit"] for r in report["rows"][1:]], [None]*3)
        self.labels["events"].pop()
        self.assertEqual(score(self.source, self.labels, "2027-01-10"), before)
        self.assertIsNone(score(self.source, self.labels, "2027-01-09")["accuracy"])

    def test_retraction(self):
        self.labels["events"][-1]["result"] = "retracted"
        report = score(self.source, self.labels, "2027-01-11")
        self.assertEqual(report["scored"], 0)
        self.assertIn("A", report["outstanding"])

    def test_reject(self):
        for patch in (dict(replaces=None), dict(id="A"), dict(recorded_on="2027-01-09"),
                      dict(effective_on="2027-01-11"), dict(case_id="other")):
            labels = deepcopy(self.labels)
            labels["events"][-1].update(patch)
            with self.assertRaises(ValueError):
                score(self.source, labels, "2027-01-11")
        self.source["predictions"][0]["percent"] = 10
        with self.assertRaises(ValueError):
            score(self.source, self.labels, "2027-01-11")
        self.source["predictions"][0]["observed_on"] = "2027-01-02"
        with self.assertRaises(ValueError):
            freeze(self.source)


if __name__ == "__main__":
    unittest.main()
