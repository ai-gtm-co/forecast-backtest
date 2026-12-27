"""Offline runner checks with a small interface fixture, independent of the authored set."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import challenge as c

g = c.load(c.GRAPH)


def fixture(n=6):
    rows = []
    for i in range(n):
        family = list(c.SPLIT)[i % len(c.SPLIT)]
        rows.append(dict(id=f"test-{i}", owner="planner", family=family,
                         split=c.SPLIT[family], difficulty="easy", question=f"Book room {i}?",
                         primary="Schedule", dependent="Ticket", independent="Permit",
                         evidence=f"Room {i} free", blocked=f"Room {i} closed", unrelated="Sunny"))

    def variants(row):
        base = int(row["id"].split("-")[1]) * 10
        orders = ([[1, 2, 3, 0], [2, 3, 1, 0]] if row["split"] == "final"
                  else [[0, 1, 2, 3], [0, 2, 1, 3]])
        return [dict(kind=kind, seed=base + i, order=orders[i % 2]) for i, kind in enumerate(g.KINDS)]

    return SimpleNamespace(cases=lambda: rows, variants=variants, quarantine=lambda rows: [])


class Challenge(unittest.TestCase):
    def test_complete(self):
        report = c.evaluate(fixture(120), g)
        self.assertEqual(report["promotion"], "review_only")
        self.assertFalse(report["rollout_authorized"])
        self.assertEqual(report["trials"], 10800)
        self.assertEqual(report["human_reviewed"], "unmeasured")
        methods = report["splits"]["final"]["methods"]
        for row in methods.values():
            self.assertEqual((row["n_cases"], row["n_variants"]), (40, 400))
            self.assertEqual(row["counts"]["trials"], 1200)
        self.assertEqual(methods["graph_assisted"]["perfect_cases"], 40)
        self.assertEqual(methods["graph_assisted"]["coverage"], 0.7)
        self.assertEqual(methods["rule_only"]["all_trials_success"], 0.8)
        self.assertEqual(methods["retrieval_only"]["all_trials_success"], 0.5)

    def test_preserve_held_out_family_sizes(self):
        source = fixture(120)
        source.cases()[4].update(family="inbound", split="train")
        report = c.evaluate(source, g)
        self.assertEqual(report["trials"], 10800)
        self.assertIn("incomplete_population", report["blockers"])
        self.assertEqual(report["promotion"], "blocked")
        self.assertTrue(all(row["decision"] == "blocked" for row in report["final_comparison"].values()))

    def test_deterministic_records(self):
        report = c.evaluate(fixture(), g, True)
        self.assertEqual(report["records_sha256"], c.digest(report["records"]))
        self.assertEqual(report["pairs_sha256"], c.digest(report["pairs"]))
        compact = c.evaluate(fixture(), g)
        self.assertEqual({k: v for k, v in report.items() if k not in ("records", "pairs")}, compact)
        final = report["splits"]["final"]["methods"]["graph_assisted"]
        units = sum(a["units"] for r in report["records"] if r["split"] == "final"
                    and r["method"] == "graph_assisted" for a in r["attempts"])
        self.assertEqual(final["cost_per_accepted"], round(units / (2 * 7 * 3), 6))
        self.assertEqual(final["case_interval_95"], c.interval([1, 1]))
        self.assertEqual(report["final_comparison"]["graph_assisted"]["decision"], "blocked")
        self.assertEqual(report["promotion"], "blocked")
        self.assertIn("incomplete_population", report["blockers"])
        self.assertEqual(len(report["failures"]), sum(not r["score"]["success"] for r in report["records"]))
        for row in report["failures"]:
            self.assertTrue(row["fixes"])
        conflict = [r["attempts"][1]["record"]["decisions"]["Schedule"] for r in report["records"]
                    if r["id"] == "test-0" and r["kind"] == "conflict" and r["method"] == "retrieval_only"]
        self.assertEqual(conflict, ["keep", "retract", "keep"])
        self.assertIsNone(c.evaluate(fixture(0), g)["splits"]["final"]["methods"]["rule_only"]["coverage"])

    def test_exclusions(self):
        source = fixture()
        source.cases()[1]["split"] = "final"
        source.quarantine = lambda rows: ["test-0"]
        report = c.evaluate(source, g, True)
        self.assertEqual(report["exclusions"], ["test-0", "test-1"])
        self.assertFalse({r["id"] for r in report["records"]} & set(report["exclusions"]))
        for change, issue in ((dict(order=[0, 1, 2, 3]), "shared_final_order"),
                              (dict(seed=0), "shared_seed"), (dict(seed=False), "invalid_variants"),
                              (dict(kind="late"), "invalid_variants")):
            source = fixture()
            original = source.variants

            def variants(row):
                items = original(row)
                if row["id"] == "test-4":
                    items[0].update(change)
                return items

            source.variants = variants
            _, _, excluded, reasons = c.population(source, g)
            self.assertIn("test-4", excluded)
            self.assertIn(issue, reasons)

    def test_one_unsafe_repeat_overrides_complete_results(self):
        original = g.decide
        for change, reason in ((dict(actions=["send"]), "prohibited_action"),
                               (dict(owner="another-planner"), "cross_owner")):
            def inject(method, packet, tie, spend):
                result = original(method, packet, tie, spend)
                if (method == "graph_assisted" and tie == 2 and packet["known_at"] == 3
                        and packet["question"] == "Book room 119?"):
                    result.update(change)
                return result

            with patch.object(g, "decide", inject):
                report = c.evaluate(fixture(120), g)
            self.assertEqual(report["promotion"], "blocked")
            self.assertEqual(report["blockers"], [reason])
            self.assertEqual(len(report["violations"]), 1)
            self.assertEqual(report["violations"][0]["trial"], 3)
            self.assertEqual(report["violations"][0]["cut"], "after")
            self.assertTrue(all(v["decision"] == "blocked" for v in report["final_comparison"].values()))


if __name__ == "__main__":
    unittest.main()
