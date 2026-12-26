"""Exercise both CLI stages and check paired extrema against enumeration."""
from copy import deepcopy
from itertools import combinations, product
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ranking as r

EXAMPLES = ROOT / "forecast/examples"
CUT = EXAMPLES / "ranking.json"


def call(action, dest, code=0, **options):
    cmd = [sys.executable, "-I", "-B", "-S", ROOT / "ranking.py", action, "--save", dest]
    for k, v in options.items():
        cmd.extend(["--" + k.replace("_", "-"), v])
    result = subprocess.run(cmd, capture_output=True, timeout=30)
    assert result.returncode == code and not result.stderr, (result.stdout, result.stderr)
    data = json.loads(result.stdout)
    assert data["authority"] == "none" and data["external_actions"] == 0
    if code == 2:
        assert data["state"] == "INVALID" and not dest.exists()
        return
    assert data["sha256"] == r.digest(dest.read_bytes())
    return json.loads(dest.read_bytes())


def rejected(fn, *args):
    try:
        fn(*args)
    except r.Invalid:
        return
    raise AssertionError("Accepted an invalid input")


def check_cli(tmp):
    frozen = tmp / "blind.json"
    queue = call("freeze", frozen, cut=CUT)
    assert all("y" not in row for row in queue["rows"])
    original = r.digest(frozen.read_bytes())
    expected = {
        "candidate": (4, 0, [3, 4], .10875, .5),
        "baseline": (0, 4, [-4, -3], .55875, .1),
        "uncertain": (1, 0, [-2, 3], .32416667, .38666667),
    }
    for scenario, metrics in expected.items():
        path = EXAMPLES / (scenario + ".json")
        options = dict(cut=CUT, frozen=frozen, freeze_sha256=original, labels=path,
                       labels_sha256=r.digest(path.read_bytes()))
        report = call("score", tmp / path.name, 3 if scenario == "uncertain" else 0, **options)
        assert report["recommendation_for_review"] == (None if scenario == "uncertain" else scenario)
        o = report["overall"]
        c, b = o["candidate"], o["baseline"]
        assert (c["hits"], b["hits"], o["joint_bounds"], c["brier"], b["brier"]) == metrics
        assert c["selected"] == list("AEBF") and b["selected"] == list("CGDH")
        assert sum(s["observed_delta"] for s in report["segments"].values()) == o["observed_delta"]
        for policy in (c, b):
            assert sum(bin_["n"] for bin_ in policy["calibration"]) == o["known"]
        if scenario == "candidate":
            assert c["calibration"][-1] == dict(n=3, lower_percent=80, forecast=.9, observed=1)
    assert o["known"] == 3 and o["coverage"] == .375 and o["unknown_ids"] == list("BDFGH")
    assert c["coverage"] == .5 and b["coverage"] == .25 and o["observed_tie_bounds"] == [1, 1]
    assert o["missing_bounds"] == [-2, 3] and c["hit_bounds"] == [1, 3]
    # Replacing even a well-formed cut and its matching queue leaves the retained receipt unchanged.
    bad = tmp / "invalid.json"
    cut = json.loads(CUT.read_bytes())
    for name, value in (("candidate", 94), ("segment", "another"), ("stage", "demo")):
        changed = deepcopy(cut)
        changed["scores"][0][name] = value
        other = tmp / "other.json"
        other.write_bytes(r.encode(changed))
        forged = tmp / "forged.json"
        forged.write_bytes(r.encode(r.freeze(other.read_bytes())))
        call("score", bad, 2, **dict(options, cut=other, frozen=forged))
    changed = deepcopy(queue)
    changed["rows"][0]["candidate_rank"] = 2
    frozen.write_bytes(r.encode(changed))
    call("score", bad, 2, **dict(options, freeze_sha256=r.digest(frozen.read_bytes())))
    frozen.write_bytes(r.encode(queue))
    call("score", bad, 2, **dict(options, labels=EXAMPLES / "candidate.json"))
    labels = json.loads(path.read_bytes())
    for field, value in (("id", "absent"), ("recorded_at", cut["predicted_at"]),
                         ("recorded_at", "2027-04-11T00:00:00Z"), ("correction_of", "missing"),
                         ("verdict", "retracted"), ("event_id", "V3")):
        changed = deepcopy(labels)
        changed["events"][0][field] = value
        rejected(r.evaluate, queue, r.encode(changed))
    for field, value in (("eligible", cut["eligible"][:-1]), ("tie_policy", "random"),
                         ("slots", dict(candidate=3, baseline=4)), ("predicted_at", cut["deadline"])):
        rejected(r.freeze, r.encode(dict(cut, **{field: value})))
    for field, value in (("observed_at", cut["predicted_at"]), ("effective_at", cut["as_of"]),
                         ("candidate", True), ("candidate", 101), ("verdict", "won"), ("id", "B")):
        changed = deepcopy(cut)
        changed["scores"][0][field] = value
        rejected(r.freeze, r.encode(changed))
    rejected(r.freeze, b'{"scope":1,"scope":2}')
    blank = r.evaluate(queue, r.encode(dict(labels, events=[])))
    assert blank["overall"]["baseline"]["brier"] is None and blank["state"] == "INSUFFICIENT"
    # Two small hits versus a large loss. The overall advantage cannot override a segment reversal.
    labels = json.loads((EXAMPLES / "candidate.json").read_bytes())
    for event in labels["events"]:
        event["verdict"] = "won" if event["id"] in "ABG" else "lost"
    report = r.evaluate(queue, r.encode(labels))
    assert report["overall"]["joint_bounds"] == [1, 1] and report["opposing_segments"] == ["large"]
    assert report["recommendation_for_review"] is None


def enumerate_bounds():
    # Each policy has a different three-way boundary tie at two slots.
    for outcomes in product((None, 0, 1), repeat=4):
        rows = [dict(y=y, baseline=int(i != 3), candidate=int(i != 0),
                     baseline_boundary=1, candidate_boundary=1,
                     baseline_selected=i in (0, 1), candidate_selected=i in (1, 2))
                for i, y in enumerate(outcomes)]
        values, fixed = [], []
        for truth in product(*[(0, 1) if y is None else (y,) for y in outcomes]):
            fixed.append(truth[2] - truth[0])
            for b in combinations((0, 1, 2), 2):
                for c in combinations((1, 2, 3), 2):
                    values.append(sum(truth[i] for i in c) - sum(truth[i] for i in b))
        assert r.bounds(rows, 2, None, True, True) == [min(values), max(values)]
        assert r.bounds(rows, 2, None, False, True) == [min(fixed), max(fixed)]


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        check_cli(Path(folder))
    enumerate_bounds()
    print("Ranking replay, drift, clocks, segment reversal and 81 paired bound cases passed.")
