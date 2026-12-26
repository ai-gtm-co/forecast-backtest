"""Round-trip the historical fixture through score-only cuts and independent labels."""
import csv
import json
import sys
from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from capture import OUTCOMES, SCORES, Invalid, assemble, design, freeze


def table(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, header.split(","), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return path


def check():
    samples = ROOT / "forecast/examples"
    spec = design(samples / "design.json")
    with (samples / "history.csv").open(encoding="utf-8") as fd:
        rows = list(csv.DictReader(fd))
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        cuts = []
        for cut in sorted(spec["roster"]):
            source = table(root / "scores.csv", SCORES, [r for r in rows if r["cut"] == cut])
            cuts.append(root / (cut + ".json"))
            assert freeze(Namespace(scores=source, out=cuts[-1]), spec)["state"] == "FROZEN"
        labels = table(root / "outcomes.csv", OUTCOMES, rows)
        args = Namespace(cuts=cuts, outcomes=labels, out=root / "full")
        assert assemble(args, spec)["state"] == "REVIEW"
        with (args.out / "history.csv").open(encoding="utf-8") as fd:
            assert list(csv.DictReader(fd)) == rows
        args.out = root / "late"
        table(labels, OUTCOMES, rows[:-1])
        assert assemble(args, spec)["state"] == "HOLD"
        args.out = root / "rejected"
        for change in ("capacity", "tamper"):
            if change == "tamper":
                cuts[0].write_bytes(cuts[0].read_bytes().replace(b'"baseline":"0.9"', b'"baseline":"0.8"'))
            try:
                assemble(args, dict(spec, slots=spec["slots"] + (change == "capacity")))
            except Invalid:
                assert not args.out.exists()
            else:
                raise AssertionError(change)
    print("Reproduced four frozen weekly cohorts. Held missing evidence and rejected revised scores or capacity.")


if __name__ == "__main__":
    check()
