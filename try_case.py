"""Reproduce one decision, an unsafe input and its repair with local fictional data."""
import json
from pathlib import Path
from shutil import copytree
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent


def need(ok, message):
    if not ok:
        raise ValueError(message)


def call(entry, *args, code=0):
    cmd = [sys.executable, "-I", "-B", "-S"]
    if entry.endswith(".py"):
        cmd.append(entry)
    else:
        cmd.extend(["-c", "import runpy,sys;sys.path.insert(0,'.');"
                    "runpy.run_module(sys.argv.pop(1),run_name='__main__',alter_sys=True)", entry])
    step = subprocess.run([*cmd, *map(str, args)], cwd=ROOT, stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=45)
    need(step.returncode == code, f"Check the {entry} example. Expected exit {code}, got {step.returncode}.")
    result = json.loads(step.stdout)
    for row in result if isinstance(result, list) else [result]:
        need(row.get("external_actions", 0) == 0 and row.get("authority", "none") == "none", "Unexpected scope")
    return result


def output(facts, *lines):
    facts["effectCount"] = 0
    print(json.dumps(facts, sort_keys=True) if "--json" in sys.argv else "\n".join(lines))


# A single weekly review slot in the first exercise. Keep all roster members fixed.
history = ROOT / "forecast/examples/history.csv"
args = ("--design", ROOT / "forecast/examples/design.json", "--input")
report = call("forecast.capacity", *args, history)
cuts = report["cohorts"]
need(report["weekly_slots"] == 1 and report["decision"] == "KEEP_BASELINE"
     and [cuts[k]["additional"] for k in ("early", "late", "all")] == [2, -2, 0], "Period reversal")
need([cuts["all"][k] for k in ("lower", "upper")] == [-1, 0], "Tie sensitivity")
with TemporaryDirectory() as work:
    path = Path(work) / "scores.csv"
    raw = history.read_bytes()
    lines = raw.splitlines(keepends=True)
    path.write_bytes(b"".join(lines[:1] + lines[2:]))
    blocked = call("forecast.capacity", *args, path, code=3)
    need(blocked["decision"] == "REPAIR_INPUTS" and blocked["state"] == "HOLD" and
         any("ROSTER_DIFFERENCE" in row for row in blocked["excluded_weeks"].values()), "Incomplete cut")
    path.write_bytes(raw)
    need(call("forecast.capacity", *args, path) == report, "Repaired forecast changed")
study = call("forecast.capacity", "--slots", 6)["cohorts"]
need([study[k]["additional"] for k in ("early", "late", "all")] == [9, -8, 1]
     and not study["all"]["robust_gain"], "Separate study")

output({"unit":"observed wins among selected deals", "cohorts":cuts, "decision":report["decision"],
        "weekly":[[r["cut"],r["additional"]] for r in report["weeks"]],
        "missing":blocked["decision"], "secondStudy":study},
       "One weekly slot · challenger leads by two wins early and gives both back later.",
       "Four weeks · each ranking selects two eventual wins. Ties allow -1 to 0 relative to baseline.",
       "Missing roster member · repair inputs. Restored scores · keep baseline.",
       "Separate six-slot study · +9 early and -8 late. No incremental sales are inferred.")
