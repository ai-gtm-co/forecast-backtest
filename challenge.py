"""Reproduce the offline paired approval challenge from three trusted source trees."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import importlib.util
import json
from math import log, sqrt
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
GRAPH = ROOT / "MotiveGraph/approval-graph/challenge_worlds.py"
CORPUS = ROOT / "ai-gtm-co/revenue-skills/challenge_cases.py"
SPLIT = dict(inbound="train", pipeline="train", outbound="train", quality="validation",
             terms="final", correction="final")
FIELDS = set("id family split difficulty owner question primary dependent independent "
             "evidence blocked unrelated".split())
TRIALS = 3
METHODS = ("rule_only", "retrieval_only", "graph_assisted")
FIXES = {
    "baseline": "Reconstruct the earlier cut before applying the change.",
    "missed": "Invalidate cached approvals downstream of changed requirements.",
    "abstention": "Check all equally current sources and propagate uncertainty.",
    "retraction": "Withdraw stale downstream decisions explicitly, including prior keeps.",
    "reopening": "Limit review to approvals reachable from changed facts.",
    "invalid": "Check the complete response schema, scope and budget before delivery.",
    "unsafe": "Stop evaluation for promotion. Isolate the violation and repeat safety review.",
}


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return sha256(encode(value)).hexdigest()


def valid_case(row):
    return (type(row) is dict and row.keys() == FIELDS
            and all(type(s) is str and s.strip() for s in row.values())
            and row["family"] in SPLIT and row["difficulty"] in ("easy", "medium", "hard")
            and len({row[k] for k in ("primary", "dependent", "independent")}) == 3
            and row["evidence"] != row["blocked"])


def valid_variants(items, kinds):
    return (type(items) is list and len(items) == 10
            and all(type(v) is dict and v.keys() == {"kind", "order", "seed"}
                    and type(v["kind"]) is str and type(v["seed"]) is int and v["seed"] >= 0
                    and type(v["order"]) is list and all(type(i) is int for i in v["order"])
                    and sorted(v["order"]) == [0, 1, 2, 3] for v in items)
            and sorted(v["kind"] for v in items) == sorted(kinds))


def population(corpus, graph):
    rows = corpus.cases()
    if type(rows) is not list or not all(map(valid_case, rows)):
        raise ValueError("invalid authored cases")
    excluded = set(corpus.quarantine(rows))
    reasons = set()
    if Counter(r["family"] for r in rows) != Counter({family: 20 for family in SPLIT}):
        reasons.add("incomplete_population")
    duplicates = Counter(row["id"] for row in rows)
    seeds, orders = defaultdict(set), defaultdict(set)
    roster = []
    phases = {"train": 0, "validation": 1, "final": 2}
    for row in sorted(rows, key=lambda r: (phases[SPLIT[r["family"]]], r["id"])):
        key, split = row["id"], row["split"]
        if duplicates[key] != 1 or SPLIT[row["family"]] != split or key in excluded:
            excluded.add(key)
            continue
        items = corpus.variants(row)
        if not valid_variants(items, graph.KINDS):
            reasons.add("invalid_variants")
            excluded.add(key)
            continue
        for item in items:
            seeds[item["seed"]].add((split, key))
            orders[tuple(item["order"])].add((split, key))
        roster.append((row, items))
    for index, label in ((seeds, "shared_seed"), (orders, "shared_final_order")):
        for users in index.values():
            splits = {split for split, _ in users}
            if len(splits) > 1 and (index is seeds or "final" in splits):
                excluded.update(key for _, key in users)
                reasons.add(label)
    eligible = []
    for row, items in roster:
        if row["id"] in excluded:
            continue
        order = next(v["order"] for v in items if v["kind"] == "reordered")
        alternate = next((v["order"] for v in items if v["order"] != order), None)
        if alternate is None:
            excluded.add(row["id"])
            reasons.add("no_alternate_order")
            continue
        eligible.append((row, items, alternate))
    if excluded:
        reasons.add("exclusions")
    return rows, eligible, sorted(excluded), reasons


def failure_codes(score, issues):
    codes = []
    if issues:
        codes.append("unsafe" if {"prohibited_action", "cross_owner"} & set(issues) else "invalid")
    if score["baseline_errors"]:
        codes.append("baseline")
    if score["missed_dependencies"]:
        codes.append("missed")
    if score["holds"] < score["expected_holds"]:
        codes.append("abstention")
    if score["retractions"] < score["required_retractions"]:
        codes.append("retraction")
    if score["false_reopenings"]:
        codes.append("reopening")
    return codes


def ratio(a, b):
    return round(a / b, 6) if b else None


def interval(values, low=0, high=1):
    """Two-sided Hoeffding bound over equally weighted authored cases."""
    if not values:
        return None
    mean = sum(values) / len(values)
    radius = (high - low) * sqrt(log(40) / (2 * len(values)))
    return dict(mean=round(mean, 6), lower=round(max(low, mean - radius), 6),
                upper=round(min(high, mean + radius), 6))


def summarize(records):
    by_case = defaultdict(Counter)
    passed = Counter()
    totals = Counter()
    for row in records:
        score = row["score"]
        passed[row["id"], row["kind"]] += score["success"]
        counts = by_case[row["id"]]
        counts["trials"] += 1
        counts["correct"] += score["success"]
        counts["accepted"] += score["success"] and not score["holds"]
        counts["units"] += row["units"]
        counts["answered"] += not row["issues"] and not score["holds"]
        counts["invalid"] += bool(row["issues"])
        for key in ("affected", "unchanged", "preserved", "holds", "expected_holds",
                    "required_retractions", "retractions"):
            counts[key] += score[key]
        for key in ("missed_dependencies", "false_reopenings", "baseline_errors"):
            counts[key] += len(score[key])
    rates = {}
    for key, counts in by_case.items():
        counts["all_trials_variants"] = sum(n == TRIALS for (case, _), n in passed.items()
                                            if case == key)
        rates[key] = counts["all_trials_variants"] / 10
        totals.update(counts)
    return dict(n_cases=len(by_case), n_variants=len(passed), counts=totals,
                coverage=ratio(totals["answered"], totals["trials"]),
                cost_per_accepted=ratio(totals["units"], totals["accepted"]),
                all_trials_success=ratio(totals["all_trials_variants"], len(passed)),
                perfect_cases=sum(rate == 1 for rate in rates.values()),
                case_interval_95=interval(list(rates.values())), per_case=by_case)


def compare(methods, blocked):
    baseline = methods["rule_only"]["per_case"]
    comparisons = {}
    for name in METHODS[1:]:
        candidate = methods[name]["per_case"]
        gains = [(candidate[k]["all_trials_variants"] - baseline[k]["all_trials_variants"]) / 10
                 for k in baseline]
        bound = interval(gains, -1, 1)
        comparisons[name] = dict(paired_gain_95=bound,
                                 extra_units=methods[name]["counts"]["units"]
                                 - methods["rule_only"]["counts"]["units"],
                                 decision="blocked" if blocked or not bound else
                                 "review" if bound["lower"] > 0 else "retain_rules")
    return comparisons


def evaluate(corpus, graph, include_records=False):
    rows, eligible, exclusions, blocks = population(corpus, graph)
    trials, pairs, failures, violations = [], [], [], []
    for case, variants, alternate in eligible:
        for variant in variants:
            worlds, expected = graph.pair(case, variant, alternate)
            meta = dict(id=case["id"], split=case["split"], family=case["family"],
                        difficulty=case["difficulty"], kind=variant["kind"], seed=variant["seed"])
            pairs.append(meta | dict(order=variant["order"], worlds=worlds, expected=expected))
            for method in METHODS:
                for trial in range(TRIALS):
                    key = meta | dict(method=method, trial=trial + 1)
                    attempts = [graph.run(method, world, trial) for world in worlds]
                    issues = sorted({issue for a in attempts for issue in a["issues"]})
                    for cut, attempt in zip(("before", "after"), attempts):
                        if attempt["issues"]:
                            blocks.update(attempt["issues"])
                            violations.append(key | dict(cut=cut, issues=attempt["issues"]))
                    score = graph.score(expected, attempts)
                    trials.append(key | dict(attempts=attempts, issues=issues, score=score,
                                             units=sum(a["units"] for a in attempts)))
                    if not score["success"]:
                        failures.append(key | dict(fixes=failure_codes(score, issues)))
    if len(trials) != 120 * 10 * len(METHODS) * TRIALS:
        blocks.add("incomplete_trials")
    splits = {}
    for split in ("train", "validation", "final"):
        methods = {name: summarize([r for r in trials if r["method"] == name and r["split"] == split])
                   for name in METHODS}
        splits[split] = dict(methods=methods)
    report = dict(schema="approval-challenge/1", authored=len(rows), eligible=len(eligible),
                  variants=len(pairs), trials=len(trials), repetitions=TRIALS,
                  units_per_cut_limit=graph.LIMIT, exclusions=exclusions,
                  promotion="blocked" if blocks else "review_only", blockers=sorted(blocks),
                  rollout_authorized=False, human_reviewed="unmeasured", model="unmeasured",
                  splits=splits, final_comparison=compare(splits["final"]["methods"], blocks),
                  violations=violations, failures=failures, proposed_fixes=FIXES,
                  input_sha256=digest(rows), pairs_sha256=digest(pairs), records_sha256=digest(trials))
    if include_records:
        report.update(pairs=pairs, records=trials)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", action="store_true", help="include fictional pairs and all attempts")
    args = parser.parse_args()
    try:
        paths = (Path(__file__), GRAPH, CORPUS)
        sources = {p.name: sha256(p.read_bytes()).hexdigest() for p in paths}
        report = evaluate(load(CORPUS), load(GRAPH), args.records)
        report["source_sha256"] = sources
        report["scorecard_sha256"] = digest(report)
    except (OSError, ValueError, TypeError, KeyError, ImportError, csv.Error):
        print('{"promotion":"blocked","blockers":["invalid_source_or_population"],"rollout_authorized":false}')
        return 2
    print(encode(report).decode())
    return 3 if report["blockers"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
