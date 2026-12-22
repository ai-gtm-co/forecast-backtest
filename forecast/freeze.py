"""Generate training and selection data only, then fit and freeze the two forecasts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import fmean

from .cohorts import OUTCOME, SNAPSHOT, STAGES, as_csv, generate, records, require, separation

HERE = Path(__file__).resolve().parent


def fit(training):
    stage, conditional = {}, {}
    for name in STAGES:
        rows = [r for r in training if r["stage"] == name]
        stage[name] = (sum(r["y"] for r in rows) + 1) / (len(rows) + 2)
        conditional[name] = {}
        for flag in ("0", "1"):
            group = [r["y"] for r in rows if str(r["flag"]) == flag]
            conditional[name][flag] = (sum(group) + 16 * stage[name]) / (len(group) + 16)
    return {"stage": stage, "conditional": conditional}


def predict(model, stage, flag, weight):
    base = model["stage"][stage]
    return base + weight * (model["conditional"][stage][str(flag)] - base)


def freeze():
    documents, blocks = {}, []
    for name in ("train", "select"):
        data, outcomes = generate(name)
        documents[name + "-snapshots.csv"] = as_csv(SNAPSHOT, data)
        documents[name + "-outcomes.csv"] = as_csv(OUTCOME, outcomes)
        blocks.append(records(name, data, outcomes))
    separation(blocks)
    training, selection = blocks
    model = fit(training)
    candidates = []
    for weight in (0.0, 0.5, 1.0):
        loss = fmean((predict(model, r["stage"], r["flag"], weight) - r["y"])**2 for r in selection)
        candidates.append({"weight": weight, "brier": loss})
    best = min(candidates, key=lambda p: (p["brier"], p["weight"]))
    spec = {"schema": "forecast-rule/1", "training_deals": len(training),
            "selection_deals": len(selection), "model": model, "selection": candidates,
            "weight": best["weight"], "lead_days": 30, "include_at": 0.5,
            "seed": 277296, "replicates": 3000, "bins": 5, "late_start": "2025-04-04",
            "review_if_upper_below": 0, "required_windows": ["complete", "late"],
            "inputs": {file: sha256(value.encode()).hexdigest() for file, value in documents.items()},
            "sources": {name: sha256((HERE / name).read_text("utf8").encode()).hexdigest()
                        for name in ("PROTOCOL.md", "cohorts.py", "freeze.py")}}
    documents["rule.json"] = json.dumps(spec, indent=2, sort_keys=True) + "\n"
    return documents, spec


def check(documents, folder):
    for name, value in documents.items():
        require((folder / name).read_text("utf8") == value)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--write-new", type=Path)
    options = cli.parse_args()
    documents, rule = freeze()
    if options.write_new:
        options.write_new.mkdir(parents=True, exist_ok=False)
        for filename, text in documents.items():
            with (options.write_new / filename).open("x", encoding="utf8", newline="\n") as f:
                f.write(text)
    else:
        check(documents, HERE / "fixed")
    print("Selection only", rule["selection"], "chosen weight", rule["weight"])
