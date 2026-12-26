"""Score a frozen fictional forecast at two knowledge cuts without refitting."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from forecast.historical import ID, check, day, unique


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def fields(row, keys):
    check(type(row) is dict and set(row) == set(keys.split()), "FIELDS")


def freeze(source):
    """No labels or evaluation dates are inputs to the forecast."""
    fields(source, "schema scope frozen_on predictions")
    check(source["schema"] == "fictional-quarter/1" and ID.fullmatch(source["scope"]), "DESIGN")
    frozen = day(source["frozen_on"])
    rows = source["predictions"]
    check(type(rows) is list and 0 < len(rows) <= 128, "COUNT")
    seen = set()
    for row in rows:
        fields(row, "case_id observed_on deadline percent policy")
        key = row["case_id"]
        check(ID.fullmatch(key) and key not in seen, "ROSTER")
        seen.add(key)
        check(day(row["observed_on"]) <= frozen < day(row["deadline"]), "FEATURE_CLOCK")
        check(type(row["percent"]) is int and 0 <= row["percent"] <= 100
              and row["policy"] in ("eligible", "manual-override"), "PREDICTION")
    return digest(source)


def score(source, register, as_of):
    pin = freeze(source)
    fields(register, "schema forecast_sha256 events")
    check(register["schema"] == "fictional-labels/1" and register["forecast_sha256"] == pin, "FREEZE")
    cut = day(as_of)
    check(day(source["frozen_on"]) <= cut, "CUTOFF")
    roster = {row["case_id"]: row for row in source["predictions"]}
    current, seen = {}, set()
    events = register["events"]
    check(type(events) is list and len(events) <= 1024, "EVENTS")
    for event in events:
        fields(event, "id case_id effective_on recorded_on result replaces")
        recorded = day(event["recorded_on"])
        if recorded > cut:
            continue
        key, name = event["case_id"], event["id"]
        check(key in roster and ID.fullmatch(name) and name not in seen, "LABEL")
        seen.add(name)
        prior = current.get(key)
        check(event["replaces"] == (prior["id"] if prior else None)
              and (prior is None or day(prior["recorded_on"]) < recorded), "CORRECTION")
        check(day(source["frozen_on"]) < day(event["effective_on"]) <= recorded
              and day(event["effective_on"]) <= day(roster[key]["deadline"]), "LABEL_CLOCK")
        check(event["result"] in ("won", "lost", "retracted")
              and (prior or event["result"] != "retracted"), "RESULT")
        current[key] = event

    exceptions, unknowns, rows = [], [], []
    for key, prediction in roster.items():
        label = current.get(key)
        mature = day(prediction["deadline"]) <= cut
        if prediction["policy"] != "eligible":
            exceptions.append(key)
        status = ("immature" if not mature else "missing" if not label else label["result"])
        if status not in ("won", "lost"):
            unknowns.append(key)
        eligible = key not in exceptions and key not in unknowns
        hit = ((prediction["percent"] >= 50) == (status == "won")) if eligible else None
        rows.append(dict(**prediction, mature=mature, status=status, hit=hit,
                         label_id=label["id"] if label else None))
    scored = [row["hit"] for row in rows if row["hit"] is not None]
    return dict(as_of=as_of, forecast_sha256=pin, rows=rows, policy_exceptions=exceptions,
                outstanding=unknowns, scored=len(scored), hits=sum(scored),
                accuracy=sum(scored)/len(scored) if scored else None)


def compare(forecast, labels, before, after):
    check(day(before) < day(after), "ORDER")
    first, last = (score(forecast, labels, cut) for cut in (before, after))
    changes = [a["case_id"] for a, b in zip(first["rows"], last["rows"], strict=True)
               if a["label_id"] != b["label_id"]]
    return dict(schema="quarter-comparison/1", fictional=True, before=first, after=last,
                changed_labels=changes, external_actions=0, authority="none")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("forecast", type=Path)
    parser.add_argument("labels", type=Path)
    parser.add_argument("before")
    parser.add_argument("after")
    args = parser.parse_args()
    try:
        inputs = [json.loads(p.read_bytes(), object_pairs_hook=unique) for p in (args.forecast, args.labels)]
        print(json.dumps(compare(*inputs, args.before, args.after), indent=2))
    except (ValueError, OSError, TypeError, RecursionError):
        parser.error("Check the forecast, label chain and cutoffs.")
