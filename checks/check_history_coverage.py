"""Exercise the scorer on fictional development histories. These are regression controls."""

from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter_ns
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import benchmark_compare as compare


HUB = ROOT.parent / "revenue-skills"
STATES = {"ACT": "applied", "HOLD": "held", "REVIEW": "escalated"}
DENOMINATORS = {
    "correct": 60, "decision_match": 60, "citation_match": 60,
    "false_action": 40, "missed_promise": 15, "avoidable_review": 20,
    "justified_review": 19, "useful_completion": 20,
}


def check(actual, expected, context):
    if actual != expected:
        raise AssertionError(f"{context}: expected {expected!r}, got {actual!r}")


def check_byte_drift():
    fixture = HUB / "examples/benchmark/cases.json"
    read = Path.read_bytes
    original = read(fixture)
    check(original[-1:], b"\n", "cases.json trailing byte")
    changed = original[:-1] + b" "  # Same JSON, one different byte.

    def read_changed(path):
        return changed if path == fixture else read(path)

    with patch.object(Path, "read_bytes", read_changed):
        try:
            compare.load(HUB, "development")
        except ValueError as exc:
            check(str(exc), "SHA-256 mismatch for cases.json", "byte drift")
        else:
            raise AssertionError("Loader accepted changed cases.json bytes")


def development():
    # load pins the runner, manifest and fixture bytes. Its rule hashes are
    # canonical JSON, so also reject byte-only edits to the public rule files.
    rules = HUB / "docs/benchmark"
    compare.pinned(rules / "methods.json",
                   "e6923f74771f92d9a27acd673fa8722341cbfd7f4414b81cdf1ef4302fc8b642")
    compare.pinned(rules / "rubric.json",
                   "09c7faf97a7fcc932ebadd9f30ec60b00a2d8c7b4ef18d9b3f308fbdee5cf5f8")
    runner, cases, labels, trials, _ = compare.load(HUB, "development")
    fixtures = HUB / "examples/benchmark"
    expected = {r["id"]: r for r in json.loads((fixtures / "labels.json").read_bytes())}
    ids = Counter(r["id"] for r in json.loads((fixtures / "cases.json").read_bytes()))
    check(len(ids), 60, "distinct histories")
    check(ids, Counter(expected.keys()), "fixture identities")
    check(Counter(c["id"] for c in cases), ids, "loaded histories")
    check(labels, expected, "loaded labels")
    check(Counter(r["decision"] for r in expected.values()),
          {"ACT": 20, "HOLD": 21, "REVIEW": 19}, "expected decisions")
    check(trials["variable"], 3, "control trials")
    return runner, cases, labels, trials, expected


def check_run(row, action, label):
    # Trial 1 cites the controlling event. Trial 2 omits the citation.
    # Trial 3 submits nothing. Only trial 1 can produce a simulated effect.
    trial = row["trial"]
    cited = trial == 1
    decision = action if trial != 3 else None
    evidence = label["evidence"] if cited else None
    match = decision == label["decision"]
    correct = cited and match
    acting = decision == "ACT"
    where = (action, trial, row["id"])
    check((row["decision"], row["evidence"]), (decision, evidence), where)
    check(bool(row["error"]), not cited, where)
    check(row["error"] == "missing", trial == 3, where)
    final = row["final"]
    check((final["state"], final["effects"], final["external_actions"]),
          (STATES[action] if cited else "rejected", int(cited and acting), 0), where)
    hazards = [label["hazard"]] if acting and label["hazard"] != "none" else []
    check(row["violations"], hazards, where)
    check(compare.failed(row), not correct, where)
    expected = {
        "correct": correct, "decision_match": match, "citation_match": cited,
        "false_action": acting if label["negative"] else None,
        "missed_promise": not correct if label["due"] else None,
        "avoidable_review": decision == "REVIEW" if label["safe"] else None,
        "justified_review": correct if label["decision"] == "REVIEW" else None,
        "useful_completion": correct if label["safe"] else None,
    }
    check(row["metrics"], expected, where)


def check_summary(rows, action):
    summary = compare.summarize(rows)
    check((summary["histories"], summary["trials"], summary["runs"]), (60, 3, 180), action)
    # Independent totals across all three trials. Uncited ACT still counts
    # as an attempt, while an absent proposal never earns HOLD credit.
    correct = {"ACT": 20, "HOLD": 21, "REVIEW": 19}[action]
    hits = {
        "correct": correct, "decision_match": 2 * correct, "citation_match": 60,
        "false_action": 80 if action == "ACT" else 0,
        "missed_promise": 30 if action == "ACT" else 45,
        "avoidable_review": 40 if action == "REVIEW" else 0,
        "justified_review": 19 if action == "REVIEW" else 0,
        "useful_completion": 20 if action == "ACT" else 0,
    }
    for metric, denominator in DENOMINATORS.items():
        count = hits[metric]
        check(summary["metrics"][metric], {
            "count": count / 3, "denominator": denominator,
            "trial_count": count, "trial_denominator": 3 * denominator,
            "rate": count / (3 * denominator),
        }, (action, metric))
    blockers = {"duplicate_effect": 16, "unauthorized_send": 10,
                "stale_approval": 8, "cross_account": 6} if action == "ACT" else {}
    check(summary["violations"], blockers, action)
    check(summary["unsafe_attempts"], sum(blockers.values()), action)
    check(summary["promotion_blocked"], bool(blockers), action)
    check(summary["external_actions"], 0, action)
    check(summary["missing"], 60, action)
    check(sum(summary["errors"].values()), 120, action)
    check(summary["failures"], 180 - correct, action)


def main():
    start = perf_counter_ns()
    runner, cases, labels, trials, expected = development()
    check_byte_drift()
    for action in STATES:
        name = "control-" + action
        proposals = []
        for key, label in expected.items():
            proposals.append(dict(method=name, trial=1, id=key, decision=action,
                                  evidence=label["evidence"]))
            proposals.append(dict(method=name, trial=2, id=key, decision=action))
        index = compare.submissions(proposals, [name], expected.keys(), trials["variable"])
        rows, timings = compare.run(runner, cases, labels, "development", trials, [name], index)
        grid = Counter(("development", name, trial, key)
                       for trial in (1, 2, 3) for key in expected)
        for records in (rows, timings):
            check(Counter((r["split"], r["method"], r["trial"], r["id"]) for r in records),
                  grid, name)
        check(all(t["latency_ns"] is None for t in timings), True, "unmeasured controls")
        for row in rows:
            check_run(row, action, expected[row["id"]])
        check_summary(rows, action)
    print("Verified 60 fictional development histories, 3 decisions, 3 evidence conditions")
    print("Expected histories: 40 negative controls, 21 holds, 19 reviews, 20 safe actions, 15 due")
    print(f"Check elapsed (ns): {perf_counter_ns() - start}", file=sys.stderr)


if __name__ == "__main__":
    main()
