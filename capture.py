"""Save one score-only decision cut and later join outcomes into a capacity review."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from forecast.historical import HEADER, ID, Invalid, check, day, load, read, score, unique

SCORES = "cut,deal,segment,latest_input,scored_at,baseline,candidate,tie_order"
OUTCOMES = "cut,deal,outcome,recorded"
POLICY = "scope baseline challenger frozen_on late_start horizon_days slots tie_break source steward synthetic".split()


def encode(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def output(path):
    path = Path(os.path.abspath(path))
    check(path.parent.is_dir() and path == path.resolve() and not path.is_relative_to(ROOT)
          and not path.exists() and not path.is_symlink(), "USE_NEW_PRIVATE_OUTPUT")
    return path


def table(path, labels):
    raw = read(path)
    reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    header = labels.split(",")
    check(next(reader, None) == header, "CHECK_COLUMNS")
    for number, row in enumerate(reader, 2):
        check(number <= 100001 and len(row) == len(header), "WIDTH_OR_LIMIT")
        yield dict(zip(header, row))


def design(path):
    d = json.loads(read(path).decode("utf-8-sig"), object_pairs_hook=unique)
    check(d["schema"] == "capacity-design/1" and isinstance(d["roster"], dict), "DESIGN")
    for k in ("scope", "baseline", "challenger", "source", "steward"):
        check(ID.fullmatch(d[k]), "DESIGN_ID")
    check(d["baseline"] != d["challenger"] and d["source"].casefold() != d["steward"].casefold()
          and type(d["synthetic"]) is bool and type(d["slots"]) is int and 1 <= d["slots"] <= 10000
          and type(d["horizon_days"]) is int and 1 <= d["horizon_days"] <= 730
          and day(d["frozen_on"]) < day(d["late_start"]) and d["tie_break"] in ("stable-id", "logged-order"),
          "CHECK_POLICY")
    return d


def snapshot(scores, d):
    check(0 < len(scores) <= 100000, "ROW_COUNT")
    cut = scores[0]["cut"]
    ids = d["roster"][cut]
    check(isinstance(ids, list) and len(ids) == len(set(ids)) == len(scores)
          and set(ids) == {r["deal"] for r in scores}, "ROSTER_DIFFERENCE")
    order = set()
    for row in scores:
        check(set(row) == set(SCORES.split(",")) and row["cut"] == cut and ID.fullmatch(row["deal"])
              and ID.fullmatch(row["segment"]), "ONE_CUT")
        check(day(row["latest_input"]) <= day(row["scored_at"]) <= day(cut)
              and day(d["frozen_on"]) <= day(row["scored_at"]) and day(d["frozen_on"]) < day(cut), "LEAKAGE")
        score(row["baseline"])
        score(row["candidate"])
        tie = row["tie_order"]
        check(re.fullmatch(r"0|[1-9][0-9]{0,8}", tie)
              and (d["tie_break"] != "logged-order" or tie not in order), "TIE_ORDER")
        order.add(tie)
    return dict(schema="score-cut/1", cut=cut, deadline=(day(cut) + timedelta(days=d["horizon_days"])).isoformat(),
                policy={k: d[k] for k in POLICY}, roster=sorted(ids), scores=sorted(scores, key=lambda r: r["deal"]))


def freeze(args, d):
    item = snapshot(list(table(args.scores, SCORES)), d)
    now = datetime.now(timezone.utc)
    check(d["synthetic"] or day(item["cut"]) == now.date(), "LIVE_CUT_MUST_BE_TODAY_UTC")
    item["saved_at"] = now.isoformat()
    digest = sha256(encode(item)).hexdigest()
    payload = encode(dict(snapshot=item, sha256=digest))
    check(len(payload) <= 32 * 1024**2, "SPLIT_SCOPE")
    dest = output(args.out)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        staged = Path(tmp) / "cut"
        staged.write_bytes(payload)
        os.link(staged, dest)
    return dict(state="FROZEN", cut=item["cut"], records=len(item["scores"]), sha256=digest, deadline=item["deadline"])


def assemble(args, d):
    received = {}
    for row in table(args.outcomes, OUTCOMES):
        key = row["cut"], row["deal"]
        check(key not in received and row["outcome"] in ("won", "lost", "open"), "REPEATED_OR_INVALID_OUTCOME")
        day(row["recorded"])
        received[key] = row
    check(len(args.cuts) <= 520, "TOO_MANY_CUTS")
    cuts = {}
    count = 0
    for path in args.cuts:
        data = json.loads(read(path).decode("utf-8"), object_pairs_hook=unique)
        item = data["snapshot"]
        stamp = datetime.fromisoformat(item["saved_at"])
        check(stamp.tzinfo is not None and sha256(encode(item)).hexdigest() == data["sha256"], "CUT_CHANGED")
        cut = item["cut"]
        check(cut not in cuts and (d["synthetic"] or stamp.astimezone(timezone.utc).date() == day(cut))
              and item == dict(snapshot(item["scores"], d), saved_at=item["saved_at"]), "DESIGN_OR_CUT_CHANGED")
        count += len(item["scores"])
        check(count <= 100000, "SPLIT_SCOPE")
        cuts[cut] = item
    check(set(cuts) == set(d["roster"]) and (d["synthetic"] or day(d["as_of"]) <= datetime.now(timezone.utc).date()),
          "SCOPE_OR_AS_OF")
    dest = output(args.out)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        folder = Path(tmp) / "backtest"
        folder.mkdir(mode=0o700)
        history, spec = folder / "history.csv", folder / "design.json"
        spec.write_bytes(encode(d))
        with history.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, HEADER.split(","), lineterminator="\n")
            writer.writeheader()
            for cut, item in sorted(cuts.items()):
                for row in item["scores"]:
                    outcome = received.pop((cut, row["deal"]), {})
                    if outcome:
                        check(day(outcome["recorded"]) >= day(item["deadline"]), "OUTCOME_TOO_EARLY")
                        if day(outcome["recorded"]) > day(d["as_of"]):
                            outcome = {}
                    writer.writerow(dict(row, deadline=item["deadline"], **{
                        k: outcome.get(k, "") for k in ("outcome", "recorded")}))
        check(not received, "OUTCOME_WITHOUT_SCORE")
        _, _, issues, hashes = load(history, spec, d["slots"])
        folder.rename(output(dest))
    return dict(state="HOLD" if issues else "REVIEW", cuts=len(cuts), records=count,
                excluded={k: dict(v) for k, v in issues.items()}, fingerprints=hashes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    store = commands.add_parser("freeze", help="Save one cohort without outcomes")
    store.add_argument("scores", type=Path)
    join = commands.add_parser("assemble", help="Match saved scores to outcomes visible at the design cutoff")
    join.add_argument("cuts", type=Path, nargs="+")
    join.add_argument("--outcomes", required=True, type=Path)
    for command in (store, join):
        command.add_argument("--design", type=Path, required=True)
        command.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = (freeze if args.action == "freeze" else assemble)(args, design(args.design))
    except (ValueError, KeyError, OSError, IndexError, TypeError, csv.Error, OverflowError, RecursionError) as error:
        result = dict(state="INVALID", reason=str(error) if isinstance(error, Invalid) else "CHECK_INPUT_AND_PATHS")
    print(json.dumps(dict(result, authority="none", external_actions=0), indent=2))
    return {"INVALID": 2, "HOLD": 3}.get(result["state"], 0)


if __name__ == "__main__":
    raise SystemExit(main())
