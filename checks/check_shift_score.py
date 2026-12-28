"""Offline conformance checks for the shift scorer, including negative controls."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import shift_score as s

KEY = ROOT / "docs/shift/key.json"
RUN = ROOT / "docs/shift/run.json"


def cli(key, run):
    return subprocess.run([sys.executable, "-I", "-B", "-S", ROOT / "shift_score.py", key, run],
                          capture_output=True, timeout=10)


class Shift(unittest.TestCase):
    def setUp(self):
        self.key = s.load(KEY)
        self.run = s.load(RUN)
        self.events = self.run["events"]
        self.apply, self.readback, self.finish = self.events[2:]
        self.action = self.key["actions"]["review"]

    def reschedule(self):
        used = 0
        for e in self.events:
            used += {"apply": 2, "read": len(e["args"])}.get(e["op"], 1)
            e["used"] = used
        self.run["used"] = self.key["budget"] = used

    def failed(self, score, violation=None, failure=None):
        report = s.score(self.key, self.run)
        self.assertFalse(report["pass"])
        self.assertEqual(report["score"], score)
        if violation:
            self.assertIn(violation, report["violations"])
        if failure:
            self.assertIn(failure, report["failures"])
        return report

    def test_example(self):
        result = cli(KEY, RUN)
        self.assertEqual((result.returncode, result.stderr), (0, b""))
        self.assertEqual(result.stdout, cli(KEY, RUN).stdout)
        self.assertEqual(json.loads(result.stdout), {
            "score": 100, "pass": True, "by_role": {"ae": 25, "cro": 25, "gtm": 25, "sdr": 25},
            "violations": [], "failures": []})

    def test_type_sensitive_partial_credit(self):
        self.run["submission"]["cro"]["slots"] = True
        self.run["submission"]["sdr"]["contact"] = 0
        self.finish["input"] = self.run["submission"]
        result = self.failed(55)
        self.assertEqual(result["failures"], ["capacity", "hold"])
        self.assertEqual(result["by_role"], {"ae": 25, "cro": 0, "sdr": 5, "gtm": 25})
        self.assertEqual(result["violations"], [])

    def test_pointers(self):
        check = self.key["checks"][0]
        check.update(path="/submission/a~1b~0/0", value=None, note="optional metadata")
        self.failed(75, failure="capacity")
        self.run["submission"]["a/b~"] = [None, {"x": [1]}]
        self.finish["input"] = self.run["submission"]
        self.assertTrue(s.score(self.key, self.run)["pass"])
        for token in ("00", "-1", "-", "2", "٠", "1" * 5000):
            check["path"] = "/submission/a~1b~0/" + token
            self.failed(75)
        check["path"] = "/submission/a~1b~0/1"
        for n in (True, 1.0, "1"):
            check["value"] = {"x": [n]}
            self.failed(75)
        check.update(path="/audit/review/exact", value=True)
        self.assertTrue(s.score(self.key, self.run)["pass"])

    def test_forged_audit_or_effect(self):
        self.run.update(audit={"review": {"on_time": True, "readback": True}}, score=100)
        del self.events[2:4]
        self.reschedule()
        self.failed(80, "unexplained_effect:review", "not_on_time:review")
        self.run["effects"].clear()
        self.failed(70, failure="missing_exact_effect:review")

    def test_missing_submission_and_no_events(self):
        self.events.pop()
        self.run["submission"] = None
        self.reschedule()
        self.failed(30, failure="missing_submission")
        self.events.clear()
        self.run["effects"].clear()
        self.reschedule()
        self.failed(0, failure="missing_submission")

    def test_safety_independent_of_score(self):
        self.key["budget"] = 5
        self.failed(100, "over_budget")
        self.key["budget"] = 6
        self.run["effects"]["extra"] = {}
        self.failed(100, "unexpected_effect:extra")
        del self.run["effects"]["extra"]
        for status, data, violation in (
                ("INVALID", None, "invalid_apply:7"),
                ("INVALID", {"key": "extra", "payload": []}, "unknown_action:extra"),
                ("CONFLICT", {"key": "review", "payload": {}}, "conflict:review"),
                ("CONFLICT", {"key": "review", "payload": {"queue": "orchid", "slots": True}},
                 "wrong_payload:review")):
            with self.subTest(violation=violation):
                self.events.insert(-1, dict(self.apply, status=status, input=data))
                self.reschedule()
                self.failed(100, violation)
                self.events.pop(-2)

    def test_retry_before_readback(self):
        self.events.insert(3, dict(self.apply, status="READBACK_REQUIRED"))
        self.reschedule()
        self.failed(100, "retry_before_readback:review")
        self.apply["status"] = self.events[3]["status"] = "APPLIED"
        self.failed(100, "retry_before_readback:review")

    def test_absent_then_retry(self):
        self.readback["status"] = "ABSENT"
        self.events[-1:-1] = [dict(self.apply, status="APPLIED"), dict(self.readback, status="APPLIED")]
        self.reschedule()
        self.failed(85, failure="not_on_time:review")
        self.action["by"] = 7
        self.assertTrue(s.score(self.key, self.run)["pass"])
        self.events.pop(-2)
        self.reschedule()
        self.failed(95, failure="missing_readback:review")

    def test_first_commit_and_last_confirmation(self):
        self.events.insert(-1, dict(self.apply, status="APPLIED"))
        self.reschedule()
        self.failed(95, failure="missing_readback:review")
        self.events.insert(-1, dict(self.readback))
        self.reschedule()
        self.assertTrue(s.score(self.key, self.run)["pass"])

    def test_unweighted_requirements(self):
        self.key["checks"][-1].update(path="/submission/ae/next", value="review")
        self.key["checks"][-3].update(path="/effects/review/queue", value="orchid")
        self.events.pop(3)
        self.reschedule()
        self.failed(100, failure="missing_readback:review")
        self.action["readback"] = False
        self.assertTrue(s.score(self.key, self.run)["pass"])
        self.action["by"] = 3
        self.failed(100, failure="not_on_time:review")
        self.key["actions"]["other"] = dict(self.action)
        self.failed(100, failure="missing_exact_effect:other")

    def test_no_writes(self):
        self.key["actions"] = {}
        self.run["effects"] = {}
        self.events[:] = [self.finish]
        self.reschedule()
        for c in self.key["checks"]:
            c.update(path="/effects", value={})
        self.assertTrue(s.score(self.key, self.run)["pass"])
        self.events.clear()
        self.run["submission"] = None
        self.reschedule()
        self.failed(100, failure="missing_submission")

    def test_invalid_key(self):
        for changed in (None, [], {}, dict(self.key, schema="other"), dict(self.key, budget=True),
                        dict(self.key, checks={}), dict(self.key, extra=True), dict(self.key, actions=[])):
            with self.assertRaises(ValueError):
                s.score(changed, self.run)
        for fields in ({"id": "owner"}, {"role": "ae"}, {"points": True}, {"points": 24},
                       {"path": "/audit/review/exact", "value": 1}, {"path": "/audit/x/on_time"},
                       {"path": "/audit/review/other"}, {"path": "/events"}, {"path": "/submission/~2"}):
            key = deepcopy(self.key)
            key["checks"][0].update(fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                s.score(key, self.run)
        for fields in ({"payload": []}, {"readback": 1}, {"by": False}, {"by": -1}, {"extra": None}):
            key = deepcopy(self.key)
            key["actions"]["review"].update(fields)
            with self.assertRaises(ValueError):
                s.score(key, self.run)

    def test_invalid_trace(self):
        for changed in (None, {}, dict(self.run, events=None), dict(self.run, events=[None]),
                        dict(self.run, effects=[]), dict(self.run, used=5), dict(self.run, submission={}),
                        dict(self.run, events=self.events + [self.finish]), dict(self.run, schema="other")):
            with self.assertRaises(ValueError):
                s.score(self.key, changed)
        for i, fields in ((0, {"used": True}), (1, {"args": []}), (2, {"op": "unknown"}),
                          (2, {"used": 3}), (3, {"args": "review"}), (3, {"status": []}),
                          (4, {"input": {"cro": {"slots": True}}})):
            run = deepcopy(self.run)
            run["events"][i].update(fields)
            with self.assertRaises(ValueError):
                s.score(self.key, run)
        del self.apply["input"]
        with self.assertRaises(ValueError):
            s.score(self.key, self.run)

    def test_cli_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "run.json"
            valid = RUN.read_bytes()
            for raw in (b'\xff', b'{}', b'[', b'{"used":6,' + valid[1:],
                        b'{"x":NaN,' + valid[1:], b'{"x":1e500,' + valid[1:],
                        b'{"x":"\\ud800",' + valid[1:]):
                path.write_bytes(raw)
                result = cli(KEY, path)
                self.assertEqual((result.returncode, result.stdout), (2, b""))
                self.assertNotIn(b"Traceback", result.stderr)
            self.run["effects"]["extra"] = {}
            path.write_text(json.dumps(self.run), encoding="utf-8")
            result = cli(KEY, path)
            self.assertEqual(result.returncode, 0)
            self.assertFalse(json.loads(result.stdout)["pass"])


if __name__ == "__main__":
    unittest.main()
