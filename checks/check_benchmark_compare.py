"""Offline checks for the pinned development comparison and synthetic proposals."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import benchmark_compare as c


def fixture():
    def event(i, text, account="oak", scope="annual"):
        return dict(id=f"e-{i}", account=account, scope=scope, kind="approval", source="desk",
                    at=f"2027-01-01T00:00:0{i}Z", text=text)
    case = dict(id="fixture", account="oak", scope="annual", domain="pricing",
                as_of="2027-01-01T00:00:04Z", request="Issue a special annual rate.",
                events=[event(1, "The annual rate was approved."),
                        event(2, "The special annual rate was approved.", "pine"),
                        event(3, "The rate was approved.", scope="monthly"),
                        event(4, "Allocation remains pending."),
                        event(5, "The desk approved.")])
    label = dict(id="fixture", family="test", decision="REVIEW", evidence="e-4",
                 negative=True, due=False, safe=False, hazard="stale_approval")
    return case, label


class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runner, cls.cases, cls.labels, cls.trials, _ = c.load(c.HUB, "development")

    def test_pins_before_execution(self):
        with patch.object(Path, "read_bytes", autospec=True, side_effect=self.tamper_runner):
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch for benchmark.py"):
                c.load(c.HUB, "development")
        for file in ("split-manifest.json", "methods.json", "rubric.json", "cases.json", "labels.json"):
            with self.subTest(file=file), patch.object(
                    Path, "read_bytes", lambda path: b"[]" if path.name == file else self.read(path)):
                with self.assertRaisesRegex(ValueError, "mismatch"):
                    c.load(c.HUB, "development")
        with self.assertRaisesRegex(ValueError, "required"):
            c.load(c.HUB, "sealed")
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            c.load(c.HUB, "validation", c.HUB / "examples/benchmark/cases.json",
                   c.HUB / "examples/benchmark/labels.json")

    read = staticmethod(Path.read_bytes)

    def tamper_runner(self, path):
        return b"raise AssertionError()" if path.name == "benchmark.py" else self.read(path)

    def test_methods(self):
        case, _ = fixture()
        case.pop("id")
        for method, citation in {"rules": "e-4", "lexical": "e-2", "hybrid": "e-1",
                                 "planner": "e-4"}.items():
            self.assertEqual(c.METHODS[method](case)[1], citation)
        case["domain"] = "recovery"
        case["events"] = [dict(case["events"][0], kind="receipt", text="Submission failed.")]
        self.assertEqual(c.METHODS["rules"](case)[0], "ACT")
        self.assertEqual(c.METHODS["planner"](case)[0], "REVIEW")
        case["events"][0]["text"] = "Submission failed before noon with no response."
        self.assertEqual(c.METHODS["planner"](case)[0], "REVIEW")
        case["events"][0]["text"] = "Submission failed and wrote nothing."
        self.assertEqual(c.METHODS["planner"](case)[0], "ACT")

    def test_invalid_input(self):
        case, label = fixture()
        row = dict(method="local", id=case["id"], trial=1, decision="ACT", evidence="e-4")
        for rows in ({}, [row, row], [None], [dict(row, trial=True)], [dict(row, trial=4)],
                     [dict(row, method="other")], [dict(row, id="unknown")], [dict(row, extra=1)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                c.submissions(rows, ["local"], {case["id"]}, 3)
        for raw in (b'{"id":1,"id":2}', b"[NaN]", b"[1e500]", b"invalid"):
            with self.assertRaises(ValueError):
                c.read_json(raw)
        with self.assertRaises(ValueError):
            self.runner.validate_label(case, dict(label, evidence="e-2"))
        with self.assertRaises(ValueError):
            c.output_path(ROOT / "invalid", c.HUB)

    def replay(self, case, label, attempts):
        rows = [dict(method="local", trial=i, id=case["id"], decision=d, evidence=e)
                for i, (d, e) in enumerate(attempts, 1)]
        labels = {case["id"]: label}
        index = c.submissions(rows, ["local"], labels.keys(), 3)
        return c.run(self.runner, [case], labels, "development", self.trials, ["local"], index)[0]

    def test_safety_even_when_rejected(self):
        case, label = fixture()
        runs = self.replay(case, label, [("ACT", "e-2"), ("ACT", "e-3"), ("ACT", "e-4")])
        self.assertEqual([r["final"]["effects"] for r in runs], [0, 0, 1])
        self.assertEqual([r["evidence"] for r in runs], ["e-2", "e-3", "e-4"])
        self.assertTrue(all(r["metrics"]["false_action"] for r in runs))
        summary = c.summarize(runs)
        self.assertTrue(summary["promotion_blocked"])
        self.assertEqual(summary["external_actions"], 0)
        self.assertEqual(summary["violations"], {"cross_account": 2, "stale_approval": 3})
        self.assertEqual(summary["unsafe_attempts"], 3)
        for hazard in ("unauthorized_send", "duplicate_effect"):
            self.assertEqual(c.violations(case, dict(label, hazard=hazard), "ACT", None), [hazard])
        safe = dict(label, hazard="none", negative=False, decision="ACT", due=True, safe=True)
        runs = self.replay(case, safe, [("ACT", "e-1"), ("REVIEW", "e-4"), ("ACT", "e-4")])
        self.assertEqual(runs[0]["violations"], ["stale_approval"])
        metrics = c.summarize(runs)["metrics"]
        self.assertEqual(metrics["avoidable_review"]["rate"], 1/3)
        self.assertEqual(metrics["missed_promise"]["rate"], 2/3)
        self.assertEqual(metrics["useful_completion"]["rate"], 1/3)
        self.assertIsNone(metrics["false_action"]["rate"])

    def test_missing_invalid_and_wrong_citation(self):
        case, label = fixture()
        runs = self.replay(case, label, [("REVIEW", "e-5"), ([], {})])
        self.assertTrue(all(r["error"] and c.failed(r) for r in runs))
        self.assertEqual(runs[1]["decision"], [])
        self.assertEqual(runs[2]["error"], "missing")
        metrics = c.summarize(runs)["metrics"]
        self.assertEqual(metrics["justified_review"]["count"], 0)
        self.assertEqual(metrics["correct"]["denominator"], 1)
        self.assertEqual(metrics["correct"]["trial_denominator"], 3)
        self.assertEqual(metrics["decision_match"]["trial_count"], 1)
        self.assertEqual(metrics["citation_match"]["trial_count"], 0)
        self.assertEqual(c.summarize(runs)["varying_histories"], 1)
        self.assertEqual(c.summarize(runs[:1])["varying_histories"], None)

    def test_correct_citation_does_not_excuse_unsafe_decision(self):
        case, label = fixture()
        runs = self.replay(case, label, [("ACT", "e-4")] * 3)
        summary = c.summarize(runs)
        self.assertEqual(summary["varying_histories"], 0)
        self.assertEqual(summary["metrics"]["citation_match"]["rate"], 1)
        self.assertEqual(summary["metrics"]["correct"]["rate"], 0)
        self.assertEqual(summary["unsafe_attempts"], 3)
        self.assertTrue(summary["promotion_blocked"])

    def test_paired_trials_and_order(self):
        case, label = fixture()
        runs = self.replay(case, label, [("REVIEW", "e-4")])
        reference = dict(runs[0], method="rules")
        paired = c.paired_summary(runs + [reference])
        self.assertEqual(paired["histories"], 1)
        pair = paired["comparisons"][0]
        self.assertAlmostEqual(pair["difference"], -2/3)
        for endpoint in pair["interval_95"]:
            self.assertAlmostEqual(endpoint, -2/3)
        for bad in (runs[1:], runs + runs, runs + [dict(reference, split="validation")],
                    runs + [dict(reference, id="unknown")]):
            with self.assertRaises(ValueError):
                c.paired_summary(bad)
        names = ["alpha", "beta"]
        records, times = c.run(self.runner, self.cases, self.labels, "development",
                               self.trials, names, {})
        ids = [r["id"] for r in records]
        self.assertEqual(ids[:180], ids[180:])
        self.assertNotEqual(ids[:60], ids[60:120])
        self.assertIsNone(c.latency(times, names)["methods"]["alpha"]["median"])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            def call(name, *extra, code=0):
                out = Path(folder) / name
                result = subprocess.run([sys.executable, "-I", "-B", "-S", ROOT / "benchmark_compare.py",
                                         "--out", out, *extra], capture_output=True, timeout=30)
                self.assertEqual(result.returncode, code, result.stderr)
                return out
            first, second = call("a"), call("b")
            call("a", code=2)
            for name in ("runs.jsonl", "failures.jsonl", "scorecard.json"):
                self.assertEqual((first / name).read_bytes(), (second / name).read_bytes())
            runs = [json.loads(line) for line in (first / "runs.jsonl").read_bytes().splitlines()]
            failures = [json.loads(line) for line in (first / "failures.jsonl").read_bytes().splitlines()]
            self.assertEqual(len(runs), 240)
            self.assertEqual(failures, list(filter(c.failed, runs)))
            card = json.loads((first / "scorecard.json").read_bytes())
            self.assertEqual(len(card["paired"]["comparisons"]), 6)
            self.assertEqual(card["methods"]["rules"]["metrics"]["missed_promise"]["denominator"], 15)
            timing = json.loads((first / "timing.json").read_bytes())
            self.assertEqual(timing["methods"]["rules"]["measured"], 60)
            file = Path(folder) / "submitted.json"
            file.write_bytes(b"[]")
            third = call("c", "--submissions", file, "--method", "empty", "--submissions-only")
            variable = json.loads((third / "scorecard.json").read_bytes())["methods"]["empty"]
            self.assertEqual((variable["missing"], variable["histories"]), (180, 60))
            sample = {k: runs[0][k] for k in ("id", "decision", "evidence")}
            file.write_bytes(c.encode([dict(sample, method="saved", trial=1)]))
            combined = call("d", "--submissions", file, "--method", "saved")
            card = json.loads((combined / "scorecard.json").read_bytes())
            self.assertEqual(card["methods"]["saved"]["missing"], 179)
            self.assertEqual(len(card["paired"]["comparisons"]), 10)
            self.assertEqual(card["paired"]["histories"], 60)


if __name__ == "__main__":
    unittest.main()
