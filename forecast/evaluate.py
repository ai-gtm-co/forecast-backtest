"""Reproduce the later synthetic cohort and verify all recorded forecasts."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from random import Random
from statistics import fmean

from .cohorts import OUTCOME, SNAPSHOT, as_csv, generate, read_csv, records, require, separation
from .freeze import HERE, check, freeze, predict

FROZEN = "6007b9302725cc6ac8e56a37a40c1ed0d35b565b"
RULE = "24b7f569e13313eb5c13d886bd8561a1744e2a8de87383e19ca89379d9f249d5"
METHODS = ("zero", "stage", "selected")
FIELDS = ("deal", "cut", "stage_name", "flag", "zero", "stage", "selected", "outcome", "on_time_win")


def load_frozen():
    fixed = HERE / "fixed"
    text = (fixed / "rule.json").read_text("utf8")
    require(sha256(text.encode()).hexdigest() == RULE)
    docs, spec = freeze()
    check(docs, fixed)
    blocks = [records(name, read_csv(fixed / (name + "-snapshots.csv"), SNAPSHOT),
                      read_csv(fixed / (name + "-outcomes.csv"), OUTCOME)) for name in ("train", "select")]
    separation(blocks)
    return spec, blocks


def score_rows(sample, rule):
    rows = []
    for r in sample:
        base = predict(rule["model"], r["stage"], r["flag"], 0)
        chosen = predict(rule["model"], r["stage"], r["flag"], rule["weight"])
        rows.append(dict(deal=r["deal"], cut=r["cut"], stage_name=r["stage"], flag=r["flag"],
                         zero=0.0, stage=base, selected=chosen, outcome=r["state"], on_time_win=r["y"]))
    return rows


def calibration(rows, method, count):
    bins = [[] for _ in range(count)]
    for r in rows:
        p = r[method]
        require(0 <= p <= 1)
        bins[min(count-1, int(p*count))].append((p, r["on_time_win"]))
    return [{"lower": i/count, "upper": (i+1)/count, "n": len(items),
             "wins": sum(y for _, y in items),
             "mean_probability": round(fmean(p for p, _ in items), 8) if items else None,
             "observed_rate": round(fmean(y for _, y in items), 8) if items else None}
            for i, items in enumerate(bins)]


def interval(values, replicates, seed):
    rng = Random(seed)
    n = len(values)
    sampled = sorted(fmean(values[rng.randrange(n)] for _ in range(n)) for _ in range(replicates))
    return [sampled[ceil(q * replicates)-1] for q in (0.025, 0.975)]


def improvement(base, selected):
    return round((base - selected) / base, 8) if base > 0 else None


def summarize(rows, rule, seed):
    require(len({r["deal"] for r in rows}) == len(rows) > 0)
    losses = {k: [(r[k] - r["on_time_win"])**2 for r in rows] for k in METHODS}
    means = {k: fmean(losses[k]) for k in METHODS}
    diffs = [s-b for s, b in zip(losses["selected"], losses["stage"], strict=True)]
    limits = interval(diffs, rule["replicates"], seed)
    cut = rule["include_at"]
    return {"deals": len(rows), "outcomes": dict(Counter(r["outcome"] for r in rows)),
            "brier": {k: round(v, 8) for k, v in means.items()},
            "relative_improvement": improvement(means["stage"], means["selected"]),
            "selected_minus_stage": round(fmean(diffs), 8),
            "paired_95": [round(x, 8) for x in limits], "resample_seed": seed,
            "decision": "REVIEW" if limits[1] < rule["review_if_upper_below"] else "RETAIN_STAGE",
            "included": {k: sum(r[k] >= cut for r in rows) for k in METHODS},
            "added": sum(r["selected"] >= cut > r["stage"] for r in rows),
            "removed": sum(r["stage"] >= cut > r["selected"] for r in rows),
            "calibration": {k: calibration(rows, k, rule["bins"]) for k in METHODS}}


def evaluate():
    rule, blocks = load_frozen()
    observations, outcomes = generate("evaluate")
    sample = records("evaluate", observations, outcomes)
    separation([*blocks, sample])
    predictions = score_rows(sample, rule)
    groups = {"complete": predictions,
              "early": [r for r in predictions if r["cut"] < rule["late_start"]],
              "late": [r for r in predictions if r["cut"] >= rule["late_start"]]}
    require([len(r) for r in groups.values()] == [448, 224, 224])
    windows = {name: summarize(rows, rule, rule["seed"] + i)
               for i, (name, rows) in enumerate(groups.items())}
    advance = all(windows[name]["decision"] == "REVIEW" for name in rule["required_windows"])
    result = {"schema": "forecast-report/1", "rule_revision": FROZEN,
              "population": "synthetic | one outcome per deal | 30 days",
              "windows": windows, "policy": "REVIEW" if advance else "RETAIN_STAGE",
              "window_reversal": windows["early"]["decision"] != windows["late"]["decision"]}
    return {"evaluate-snapshots.csv": as_csv(SNAPSHOT, observations),
            "evaluate-outcomes.csv": as_csv(OUTCOME, outcomes),
            "predictions.csv": as_csv(FIELDS, ([row[k] for k in FIELDS] for row in predictions)),
            "summary.json": json.dumps(result, indent=2, sort_keys=True) + "\n"}, result


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--write-new", type=Path)
    options = cli.parse_args()
    docs, result = evaluate()
    if options.write_new:
        options.write_new.mkdir(parents=True, exist_ok=False)
        for filename, text in docs.items():
            with (options.write_new / filename).open("x", encoding="utf8", newline="\n") as f:
                f.write(text)
    else:
        check(docs, HERE / "observed")
    for key, report in result["windows"].items():
        print(key, json.dumps({k: v for k, v in report.items() if k != "calibration"}))
    print("Decision", result["policy"])
