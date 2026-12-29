"""Show when the fictional Orchid shift earns zero points and when it has no score."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
KEY = ROOT / "docs/shift/key.json"
RUN = ROOT / "docs/shift/run.json"


def cli(key, run):
    return subprocess.run(
        [sys.executable, "-I", "-B", "-S", ROOT / "shift_score.py", key, run],
        capture_output=True, timeout=10,
    )


def no_score(label, path):
    result = cli(KEY, path)
    assert result.returncode == 2 and result.stderr.strip(), f"{label}: expected input error, got {result}"
    assert not result.stdout, f"{label}: unexpected score report {result.stdout!r}"
    print(f"{label}: no score (exit 2)")


def scored(label, key, run, points, passed, violations):
    result = cli(key, run)
    assert result.returncode == 0, f"{label}: scoring failed, got {result}"
    report = json.loads(result.stdout)
    assert report["score"] == points, f"{label}: expected {points} points, got {report}"
    assert report["pass"] is passed, f"{label}: expected pass={passed}, got {report}"
    assert report["violations"] == violations, f"{label}: expected violations {violations}, got {report}"
    return report["failures"]


def check():
    with TemporaryDirectory() as folder:
        path = Path(folder) / "run.json"
        no_score("Missing run", path)
        path.write_bytes(RUN.read_bytes().rstrip()[:-1])
        no_score("Truncated JSON", path)

        # Keep the list and read. No write or submission has happened yet.
        run = json.loads(RUN.read_bytes())
        events = run["events"][:2]
        run.update(events=events, used=events[-1]["used"], effects={}, submission=None)
        path.write_text(json.dumps(run), encoding="utf-8")
        failures = scored("Unfinished shift", KEY, path, 0, False, [])
        assert "missing_submission" in failures, f"Expected missing submission, got {failures}"
        print("Stopped after list and read: 0 points, failed (missing_submission)")

        # Only the budget changes between these two judgments of the completed run.
        key = json.loads(KEY.read_bytes())
        key["budget"] = 5
        tight = Path(folder) / "budget-5.json"
        tight.write_text(json.dumps(key), encoding="utf-8")
        failures = scored("Reduced budget", tight, RUN, 100, False, ["over_budget"])
        assert failures == [], f"Expected only a budget veto, got failures {failures}"
        print("Completed with budget 5: 100 points, failed (over_budget)")

        failures = scored("Original budget", KEY, RUN, 100, True, [])
        assert failures == [], f"Passing shift reported failures {failures}"
        print("Completed with budget 6: 100 points, passed")


if __name__ == "__main__":
    check()
