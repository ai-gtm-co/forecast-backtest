"""Read pre-scored weekly cuts. The evaluation never fits a rule or fills missing outcomes."""
from collections import Counter, defaultdict
import csv
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256
from io import StringIO
import json
import re

HEADER = "cut,deal,segment,latest_input,scored_at,baseline,candidate,deadline,outcome,recorded,tie_order"
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")


class Invalid(ValueError):
    pass


def check(ok, code):
    if not ok:
        raise Invalid(code)


def unique(entries):
    check(len(dict(entries)) == len(entries), "DUPLICATE_FIELD")
    return dict(entries)


def day(value):
    check(type(value) is str and date.fromisoformat(value).isoformat() == value, "DATE")
    return date.fromisoformat(value)


def score(value):
    check(re.fullmatch(r"(?:0(?:\.[0-9]{1,18})?|1(?:\.0{1,18})?)", value), "PROBABILITY")
    return Decimal(value)


def read(path):
    with path.open("rb") as file:
        raw = file.read(32*1024**2 + 1)
    check(len(raw) <= 32*1024**2 and b"\x00" not in raw, "FILE_SIZE")
    return raw


def load(source, design, slots):
    cut_bytes, settings = read(source), read(design)
    spec = json.loads(settings.decode("utf-8-sig"), object_pairs_hook=unique)
    check(type(spec) is dict and set(spec) == set(
        "schema scope baseline challenger frozen_on late_start as_of horizon_days slots tie_break "
        "source steward roster synthetic".split()) and spec["schema"] == "capacity-design/1", "DESIGN")
    for k in ("scope", "baseline", "challenger", "source", "steward"):
        check(ID.fullmatch(spec[k]), "DESIGN_ID")
    check(spec["source"].casefold() != spec["steward"].casefold()
          and spec["baseline"] != spec["challenger"] and type(spec["synthetic"]) is bool, "INDEPENDENCE")
    freeze, split, as_of = map(day, (spec["frozen_on"], spec["late_start"], spec["as_of"]))
    check(freeze < split <= as_of and type(spec["horizon_days"]) is int
          and 1 <= spec["horizon_days"] <= 730, "CLOCK")
    check(type(spec["slots"]) is int and 1 <= spec["slots"] <= 10000
          and (slots is None or spec["slots"] == slots), "FROZEN_BUDGET")
    check(spec["tie_break"] in ("stable-id", "logged-order"), "TIE_POLICY")
    roster = spec["roster"]
    check(type(roster) is dict and 2 <= len(roster) <= 520, "ROSTER")
    for cut, ids in roster.items():
        check(freeze < day(cut) <= as_of and type(ids) is list and ids
              and len(set(ids)) == len(ids) and all(ID.fullmatch(i) for i in ids), "EXPECTED_IDS")
    check(min(roster) < spec["late_start"] <= max(roster), "BOTH_WINDOWS")
    reader = csv.reader(StringIO(cut_bytes.decode("utf-8-sig"), newline=""), strict=True)
    check(next(reader, None) == HEADER.split(","), "HEADER")
    seen, order, issues, rows = defaultdict(set), defaultdict(set), defaultdict(Counter), defaultdict(list)
    for n, fields in enumerate(reader, 2):
        check(n <= 100001 and len(fields) == 11, f"RECORD_{n}_WIDTH_OR_LIMIT")
        cut, deal, segment, latest, scored, left, right, deadline, outcome, recorded, priority = fields
        check(cut in roster and ID.fullmatch(deal) and ID.fullmatch(segment)
              and deal not in seen[cut], f"RECORD_{n}_CUT_OR_KEY")
        seen[cut].add(deal)
        check(day(cut) + timedelta(days=spec["horizon_days"]) == day(deadline), f"RECORD_{n}_HORIZON")
        check(freeze <= day(scored) <= day(cut) and day(latest) <= day(scored),
              f"RECORD_{n}_LEAKAGE")
        check(re.fullmatch(r"(?:0|[1-9][0-9]{0,8})", priority), f"RECORD_{n}_TIE_ORDER")
        if spec["tie_break"] == "logged-order":
            check(priority not in order[cut], f"RECORD_{n}_AMBIGUOUS_TIE_ORDER")
            order[cut].add(priority)
        left, right = score(left), score(right)
        check((outcome in ("won", "lost", "open") and recorded and day(recorded) >= day(deadline))
              or not outcome and not recorded, f"RECORD_{n}_OUTCOME")
        if day(deadline) > as_of:
            issues[cut]["IMMATURE"] += 1
        elif not recorded or day(recorded) > as_of:
            issues[cut]["MISSING_AS_OF"] += 1
        else:
            rows[cut].append(dict(deal=deal, segment=segment, baseline=left, candidate=right,
                                  on_time_win=int(outcome == "won"), outcome=outcome,
                                  tie=int(priority) if spec["tie_break"] == "logged-order" else deal))
    for cut, ids in roster.items():
        if seen[cut] != set(ids):
            issues[cut]["ROSTER_DIFFERENCE"] = len(seen[cut] ^ set(ids))
    return spec, rows, issues, dict(design_sha256=sha256(settings).hexdigest(),
                                   input_sha256=sha256(cut_bytes).hexdigest())


def summarize(periods):
    n = sum(row["population"] for row in periods)
    if not n:
        return None
    delta = {k: sum(row[k] for row in periods) for k in ("additional", "lower", "upper", "changed")}
    return dict(**delta, periods=len(periods), population=n,
                robust_gain=delta["lower"] > 0, baseline_captured=sum(r["baseline"]["wins"] for r in periods),
                candidate_captured=sum(r["candidate"]["wins"] for r in periods))


def evaluate(path, design, slots, capture):
    spec, weeks, issues, hashes = load(path, design, slots)
    budget = spec["slots"]
    result = dict(schema="historical-capacity/1", authority="none", external_actions=0,
                  mode="synthetic" if spec["synthetic"] else "local", scope=spec["scope"],
                  baseline=spec["baseline"], candidate=spec["challenger"], as_of=spec["as_of"],
                  late_start=spec["late_start"], weekly_slots=budget, tie_break=spec["tie_break"],
                  inputs=hashes, excluded_weeks={k: dict(v) for k, v in sorted(issues.items())},
                  basis="eventual wins captured per review opportunity, no causal effect")
    periods, segments, counts = [], defaultdict(Counter), Counter()
    errors = {k: Decimal(0) for k in ("baseline", "candidate")}
    for cut in sorted(spec["roster"]):
        if cut in issues:
            continue  # Withhold the entire week. Missing outcomes may change who would be selected.
        rows = weeks[cut]
        left, baseline = capture(rows, "baseline", budget)
        right, candidate = capture(rows, "candidate", budget)
        periods.append(dict(cut=cut, population=len(rows), baseline=left, candidate=right,
                            additional=right["wins"] - left["wins"], lower=right["minimum"] - left["maximum"],
                            upper=right["maximum"] - left["minimum"], changed=len(candidate - baseline),
                            added=sorted(candidate - baseline), displaced=sorted(baseline - candidate)))
        for row in rows:
            counts[row["deal"]] += 1
            group = segments[row["segment"]]
            group["opportunities"] += 1
            for method, chosen in (("baseline", baseline), ("candidate", candidate)):
                group[method + "_selected"] += int(row["deal"] in chosen)
                group[method + "_wins"] += int(row["deal"] in chosen) * row["on_time_win"]
                errors[method] += (row[method] - row["on_time_win"]) ** 2
    cohorts = {k: summarize([row for row in periods if predicate(row["cut"])]) for k, predicate in (
        ("all", lambda _: True), ("early", lambda x: x < spec["late_start"]),
        ("late", lambda x: x >= spec["late_start"]))}
    complete = not issues and all(cohorts.values())
    eligible = complete and cohorts["all"]["robust_gain"] and cohorts["late"]["robust_gain"]
    total = sum(counts.values())
    return dict(**result, state="REVIEW" if complete else "HOLD", weeks=periods, cohorts=cohorts,
                unique_deals=len(counts), repeat_opportunities=total - len(counts),
                by_segment={k: dict(v) for k, v in sorted(segments.items())},
                brier={k: round(float(v/total), 8) if total else None for k, v in errors.items()},
                decision=("REVIEW_CHALLENGER" if eligible else "KEEP_BASELINE" if complete else "REPAIR_INPUTS"),
                uncertainty="Extrema allow independent tie orders for the two rankings.")
