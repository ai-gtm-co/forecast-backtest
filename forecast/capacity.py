"""Compare two frozen rankings at a bounded number of weekly review slots."""
import argparse
from collections import defaultdict
import json
from itertools import groupby
from operator import itemgetter

from .cohorts import generate, records, require, separation
from .evaluate import load_frozen, score_rows


def capture(rows, method, capacity):
    """Stable ID order is one operational tie break. Also show all possible tie outcomes."""
    ordered = sorted(rows, key=lambda r: (-r[method], r.get("tie", r["deal"])))
    selected = ordered[:capacity]
    wins = sum(r["on_time_win"] for r in selected)
    lower = upper = 0
    remaining = capacity
    for _, tied in groupby(ordered, key=itemgetter(method)):
        tied = list(tied)
        take = min(remaining, len(tied))
        favorable = sum(r["on_time_win"] for r in tied)
        lower += max(0, take - (len(tied)-favorable))
        upper += min(take, favorable)
        remaining -= take
    require(lower <= wins <= upper)
    return dict(wins=wins, minimum=lower, maximum=upper, slots=len(selected)), {r["deal"] for r in selected}


def review(slots):
    require(type(slots) is int and 0 <= slots <= 28)
    rule, earlier = load_frozen()
    sample = records("evaluate", *generate("evaluate"))
    separation([*earlier, sample])
    weeks = defaultdict(list)
    for row in score_rows(sample, rule):
        weeks[row["cut"]].append(row)
    periods = []
    for date, rows in sorted(weeks.items()):
        stage, left = capture(rows, "stage", slots)
        candidate, right = capture(rows, "selected", slots)
        periods.append(dict(cut=date, stage=stage, candidate=candidate, changed=len(right-left),
                            additional=candidate["wins"]-stage["wins"],
                            lower=candidate["minimum"]-stage["maximum"],
                            upper=candidate["maximum"]-stage["minimum"]))
    summaries = {}
    for name, window in (("all", periods), ("early", [x for x in periods if x["cut"] < rule["late_start"]]),
                         ("late", [x for x in periods if x["cut"] >= rule["late_start"]])):
        result = {field: sum(w[field] for w in window) for field in ("additional", "lower", "upper", "changed")}
        summaries[name] = dict(result, periods=len(window), robust_gain=result["lower"] > 0)
    return dict(schema="forecast-capacity/1", mode="synthetic", authority="none",
                weekly_slots=slots, cohorts=summaries, weeks=periods)


def memo(report):
    groups = report["cohorts"]
    decision = report.get("decision") or ("REVIEW_CHALLENGER" if
        all(groups[k]["robust_gain"] for k in ("all", "late")) else "KEEP_BASELINE")
    noun = "slot" if report["weekly_slots"] == 1 else "slots"
    lines = [f"{decision}   {report['weekly_slots']} weekly {noun}   {report['mode']}"]
    for name, row in groups.items():
        if row:
            lines.append(f"{name:6} {row['additional']:+d} wins selected   "
                         f"tie range {row['lower']:+d} to {row['upper']:+d}   {row['periods']} cuts")
    for cut, issues in list(report.get("excluded_weeks", {}).items())[:5]:
        lines.append(f"Withheld {cut}   {', '.join(issues)}")
    lines.append("Restore every missing observation or outcome before comparing policies."
                 if decision == "REPAIR_INPUTS" else
                 "Compare the later cuts and displaced deals before changing policy. No causal gain is implied.")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    from pathlib import Path
    import csv

    parser.add_argument("--slots", type=int, help="Synthetic capacity or a check against the frozen budget")
    parser.add_argument("--input", type=Path, help="Private CSV of weekly scores and matured outcomes")
    parser.add_argument("--design", type=Path, help="Frozen policy and independent roster")
    parser.add_argument("--memo", action="store_true", help="Print the policy decision and tie ranges")
    args = parser.parse_args()
    if args.input or args.design:
        from .historical import Invalid, evaluate
        if not (args.input and args.design):
            parser.error("Supply both the native score file and the frozen design.")
        try:
            report = evaluate(args.input, args.design, args.slots, capture)
            print(memo(report) if args.memo else json.dumps(report, indent=2))
            raise SystemExit(3 if report["state"] == "HOLD" else 0)
        except (ValueError, KeyError, TypeError, OverflowError, RecursionError, OSError, csv.Error) as exc:
            print(json.dumps(dict(state="INVALID", reason=str(exc) if isinstance(exc, Invalid) else "CHECK_INPUT")))
            raise SystemExit(2)
    if args.slots is not None and not 0 <= args.slots <= 28:
        parser.error("Synthetic capacity ranges from zero to 28.")
    report = review(6 if args.slots is None else args.slots)
    print(memo(report) if args.memo else json.dumps(report, indent=2))
