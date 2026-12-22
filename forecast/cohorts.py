"""Deterministic fictional data. Only the named partition is generated per call."""
from collections import defaultdict
import csv
from datetime import date, timedelta
from io import StringIO
from random import Random

BLOCKS = {
    "train": ("2024-01-05", 32, 42019, "T"),
    "select": ("2024-10-04", 12, 78203, "S"),
    "evaluate": ("2025-02-07", 16, 241895, "E"),
}
LEAD = 30
PER_WEEK = 28
STAGES = ("initial", "qualified", "proposal")
SNAPSHOT = ("deal", "snapshot", "deadline", "stage", "flag")
OUTCOME = ("deal", "deadline", "state")


def require(ok):
    if not ok:
        raise ValueError("Invalid forecast partition or record")


def generate(partition):
    origin, weeks, seed, prefix = BLOCKS[partition]
    rng = Random(seed)
    observations, outcomes = [], []
    for week in range(weeks):
        cut = date.fromisoformat(origin) + timedelta(weeks=week)
        due = (cut + timedelta(days=LEAD)).isoformat()
        drift = partition == "evaluate" and week >= 8
        for ix in range(PER_WEEK):
            deal = f"{prefix}{week:02}{ix:02}"
            stage = rng.randrange(len(STAGES))
            flag = rng.randrange(2)
            base = (0.23, 0.45, 0.68)[stage]
            delta = (1 if flag else -1) * (-0.19 if drift else 0.19)
            won = rng.random() < base + delta
            unresolved = rng.random() < 0.28
            state = "won" if won else "open" if unresolved else "lost"
            outcomes.append((deal, due, state))
            for offset, step, evidence in [(-14, max(0, stage-1), 0),
                                           (0, stage, flag),
                                           (14, min(2, stage+int(won)), int(won))]:
                day = (cut + timedelta(days=offset)).isoformat()
                observations.append((deal, day, due, STAGES[step], str(evidence)))
    rng.shuffle(observations)
    rng.shuffle(outcomes)
    return observations, outcomes


def as_csv(fields, rows):
    buf = StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(fields)
    writer.writerows(rows)
    return buf.getvalue()


def read_csv(path, fields):
    with path.open(encoding="utf8", newline="") as f:
        reader = csv.reader(f, strict=True)
        require(tuple(next(reader)) == fields)
        rows = [tuple(row) for row in reader]
    require(all(len(row) == len(fields) for row in rows))
    return rows


def records(partition, observations, outcomes):
    origin, weeks, _, prefix = BLOCKS[partition]
    expected = {f"{prefix}{w:02}{j:02}": date.fromisoformat(origin) + timedelta(weeks=w)
                for w in range(weeks) for j in range(PER_WEEK)}
    population, labels = defaultdict(dict), {}
    for deal, stamp, deadline, stage, flag in observations:
        require(deal in expected and stage in STAGES and flag in ("0", "1"))
        cut = expected[deal]
        offset = (date.fromisoformat(stamp) - cut).days
        require(stamp == (cut + timedelta(days=offset)).isoformat())
        require(deadline == (cut + timedelta(days=LEAD)).isoformat())
        require(offset in {-14, 0, 14} and offset not in population[deal])
        population[deal][offset] = (stage, int(flag))
    for deal, deadline, state in outcomes:
        require(deal in expected and deal not in labels and state in {"won", "lost", "open"})
        require(deadline == (expected[deal] + timedelta(days=LEAD)).isoformat())
        labels[deal] = state
    require(set(expected) == set(labels) == set(population))
    result = []
    for deal, cut in expected.items():
        require(set(population[deal]) == {-14, 0, 14})
        stage, flag = population[deal][0]
        result.append({"deal": deal, "cut": cut.isoformat(), "stage": stage, "flag": flag,
                       "state": labels[deal], "y": int(labels[deal] == "won")})
    return result


def separation(partitions):
    prior = None
    seen = set()
    for records_in_block in partitions:
        ids = {r["deal"] for r in records_in_block}
        require(ids and len(ids) == len(records_in_block) and ids.isdisjoint(seen))
        dates = [date.fromisoformat(r["cut"]) for r in records_in_block]
        require(prior is None or prior < min(dates) - timedelta(days=14))
        prior = max(dates) + timedelta(days=LEAD)
        seen.update(ids)
