"""Freeze a fictional review queue, then replay it against separately retained verdicts."""
from argparse import ArgumentParser
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from forecast.historical import ID, Invalid, check, read, unique

METHODS = ("baseline", "candidate")
STAGES = {"new": 20, "qualified": 40, "demo": 60, "proposal": 80}
AUTHORITY = dict(fictional=True, authority="none", external_actions=0)


def digest(raw):
    return sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def fields(row, names):
    check(isinstance(row, dict) and set(row) == set(names.split()), "FIELDS")


def stamp(value):
    parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    check(parsed.strftime("%Y-%m-%dT%H:%M:%SZ") == value, "UTC_SECONDS")
    return parsed


def freeze(raw):
    cut = json.loads(raw, object_pairs_hook=unique)
    fields(cut, "schema cut_id scope eligible feature_cutoff predicted_at deadline as_of "
                "tie_policy slots scores")
    check(cut["schema"] == "fictional-ranking/1" and ID.fullmatch(cut["cut_id"])
          and ID.fullmatch(cut["scope"]) and cut["tie_policy"] == "id-ascending", "DESIGN")
    cutoff, prediction, deadline, as_of = (stamp(cut[k]) for k in
                                           ("feature_cutoff", "predicted_at", "deadline", "as_of"))
    check(cutoff <= prediction < deadline <= as_of, "CLOCKS")
    ids, scores, slots = cut["eligible"], cut["scores"], cut["slots"]
    fields(slots, "baseline candidate")
    check(isinstance(ids, list) and isinstance(scores, list) and 0 < len(ids) <= 128
          and len(ids) == len(set(ids)) == len(scores)
          and all(ID.fullmatch(i) for i in ids) and set(ids) == {r["id"] for r in scores}, "ROSTER")
    check(all(type(s) is int and 0 < s <= len(ids) for s in slots.values())
          and slots["baseline"] == slots["candidate"], "SLOTS")
    rows = []
    for r in scores:
        fields(r, "id segment effective_at observed_at stage candidate")
        check(ID.fullmatch(r["segment"]) and r["stage"] in STAGES and type(r["candidate"]) is int
              and 0 <= r["candidate"] <= 100, "FEATURES")
        check(stamp(r["effective_at"]) <= cutoff and stamp(r["observed_at"]) <= cutoff, "LEAKAGE")
        rows.append(dict(r, baseline=STAGES[r["stage"]]))
    check(len({r["segment"] for r in rows}) <= 12, "SEGMENTS")
    for method in METHODS:
        ordered = sorted(rows, key=lambda r: (-r[method], r["id"]))
        boundary = ordered[slots[method] - 1][method]
        for rank, row in enumerate(ordered, 1):
            row[method + "_rank"] = rank
            row[method + "_boundary"] = boundary
    sources = ("ranking.py", "forecast/__init__.py", "forecast/historical.py")
    return dict(schema="blind-queue/1", **AUTHORITY, cut_sha256=digest(raw),
                implementation={name: digest(read(ROOT / name)) for name in sources},
                design={k: v for k, v in cut.items() if k != "scores"},
                stage_percent=STAGES, rows=sorted(rows, key=lambda r: r["id"]))


def outcomes(queue, raw):
    labels = json.loads(raw, object_pairs_hook=unique)
    fields(labels, "schema scope cut_id deadline scenario events")
    design = queue["design"]
    check(labels["schema"] == "fictional-outcomes/1" and ID.fullmatch(labels["scenario"])
          and all(labels[k] == design[k] for k in ("scope", "cut_id", "deadline")), "LABEL_SCOPE")
    seen, current, truth = set(), {}, {}
    events = labels["events"]
    check(isinstance(events, list) and len(events) <= 1024, "EVENTS")
    for e in events:
        fields(e, "event_id id recorded_at verdict correction_of")
        deal, key = e["id"], e["event_id"]
        check(deal in design["eligible"] and ID.fullmatch(key) and key not in seen
              and e["verdict"] in ("won", "lost", "retracted"), "LABEL")
        recorded = stamp(e["recorded_at"])
        check(stamp(design["deadline"]) <= recorded <= stamp(design["as_of"]), "LABEL_CLOCK")
        prior, when = current.get(deal, (None, None))
        check(e["correction_of"] == prior and (prior is not None or e["verdict"] != "retracted")
              and (when is None or recorded > when), "CORRECTION")
        seen.add(key)
        current[deal] = key, recorded
        truth[deal] = {"won": 1, "lost": 0, "retracted": None}[e["verdict"]]
    return labels["scenario"], truth, events


def ratio(total, n):
    return round(total / n, 8) if n else None


def quality(rows, method):
    known = [r for r in rows if r["y"] is not None]
    bins = []
    for i in range(5):
        group = [r for r in known if min(4, r[method] // 20) == i]
        bins.append(dict(lower_percent=20*i, n=len(group),
                         forecast=ratio(sum(r[method] for r in group), 100*len(group)),
                         observed=ratio(sum(r["y"] for r in group), len(group))))
    error = sum((r[method] - 100*r["y"])**2 for r in known)
    selected = [r for r in rows if r[method + "_selected"]]
    hits = sum(r["y"] == 1 for r in selected)
    missing = sum(r["y"] is None for r in selected)
    return dict(selected=[r["id"] for r in sorted(selected, key=lambda r: r[method + "_rank"])],
                slots=len(selected), hits=hits, unknown=missing,
                coverage=ratio(len(selected)-missing, len(selected)), hit_bounds=[hits, hits+missing],
                brier=ratio(error, 10000*len(known)), calibration=bins)


def bounds(rows, slots, segment, vary_ties, vary_unknowns):
    """Extrema of paired hit differences. A shared unknown has one verdict in both queues."""
    # State counts slots consumed globally even when measuring just one segment.
    states = {(0, 0): (0, 0)}
    for position, row in enumerate(rows, 1):
        remaining = len(rows) - position
        choices = []
        for m in METHODS:
            if vary_ties and row[m] == row[m + "_boundary"]:
                choices.append((0, 1))
            else:
                choices.append((int(row[m + "_selected"]),))
        y = row["y"] if segment is None or row["segment"] == segment else 0
        next_states = {}
        for (left, right), (low, high) in states.items():
            for b in choices[0]:
                for c in choices[1]:
                    key = left+b, right+c
                    if max(key) > slots or min(key) + remaining < slots:
                        continue
                    delta = c-b
                    if y is None:
                        lo, hi = (min(0, delta), max(0, delta)) if vary_unknowns else (0, 0)
                    else:
                        lo = hi = delta*y
                    old = next_states.get(key, (slots, -slots))
                    next_states[key] = min(old[0], low+lo), max(old[1], high+hi)
        states = next_states
    return list(states[slots, slots])


def compare(rows, slots, segment=None):
    group = [r for r in rows if segment is None or r["segment"] == segment]
    known = sum(r["y"] is not None for r in group)
    policies = {m: quality(group, m) for m in METHODS}
    return dict(population=len(group), known=known, coverage=ratio(known, len(group)),
                unknown_ids=[r["id"] for r in group if r["y"] is None], **policies,
                observed_delta=policies["candidate"]["hits"] - policies["baseline"]["hits"],
                observed_tie_bounds=bounds(rows, slots, segment, True, False),
                missing_bounds=bounds(rows, slots, segment, False, True),
                joint_bounds=bounds(rows, slots, segment, True, True))


def evaluate(queue, raw):
    scenario, truth, events = outcomes(queue, raw)
    slots = queue["design"]["slots"]["baseline"]
    rows = [dict(r, y=truth.get(r["id"]), **{m + "_selected": r[m + "_rank"] <= slots for m in METHODS})
            for r in queue["rows"]]
    overall = compare(rows, slots)
    segments = {s: compare(rows, slots, s) for s in sorted({r["segment"] for r in rows})}
    low, high = overall["joint_bounds"]
    direction = "candidate" if low > 0 else "baseline" if high < 0 else None
    unstable = [s for s, v in segments.items() if (direction == "candidate" and v["joint_bounds"][0] < 0)
                or (direction == "baseline" and v["joint_bounds"][1] > 0)]
    choice = None if unstable else direction
    return dict(schema="ranking-comparison/1", **AUTHORITY, scenario=scenario, design=queue["design"],
                freeze_sha256=digest(encode(queue)), labels_sha256=digest(raw),
                implementation=queue["implementation"], cut_sha256=queue["cut_sha256"],
                events=events, rows=rows, overall=overall, segments=segments,
                opposing_segments=unstable, recommendation_for_review=choice,
                state="REVIEW" if choice else "INSUFFICIENT",
                basis="Fictional predictive comparison only. No treatment effect or execution authority.")


def save(path, raw):
    path = path.absolute()
    check(path == path.resolve() and not path.is_relative_to(ROOT)
          and not any((p / ".git").exists() for p in path.parents), "PRIVATE_OUTPUT")
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(path, flags, 0o600), "wb") as stream:
        stream.write(raw)


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("freeze", "score"):
        command = commands.add_parser(action)
        command.add_argument("--cut", required=True, type=Path)
        command.add_argument("--save", required=True, type=Path)
        if action == "score":
            for name in ("frozen", "labels"):
                command.add_argument("--" + name, required=True, type=Path)
            for name in ("freeze", "labels"):
                command.add_argument("--" + name + "-sha256", required=True)
    args = parser.parse_args()
    try:
        queue = freeze(read(args.cut))
        original = encode(queue)
        if args.action == "freeze":
            result, state = queue, "FROZEN"
        else:
            check(digest(original) == args.freeze_sha256 and read(args.frozen) == original, "FREEZE_DRIFT")
            labels = read(args.labels)
            check(digest(labels) == args.labels_sha256, "LABEL_DRIFT")
            result = evaluate(queue, labels)
            state = result["state"]
        raw = encode(result)
        save(args.save, raw)
        print(json.dumps(dict(state=state, sha256=digest(raw), **AUTHORITY)))
        return 3 if state == "INSUFFICIENT" else 0
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError) as error:
        print(json.dumps(dict(state="INVALID", reason=str(error) if isinstance(error, Invalid)
                              else "CHECK_INPUT_AND_PATHS", **AUTHORITY)))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
