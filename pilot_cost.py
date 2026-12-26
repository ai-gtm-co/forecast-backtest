"""Compare fictional 90-day changes against continuing the current process."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from forecast.historical import check, read, unique

OPTIONS = ("eliminate", "simplify", "standardize", "assist", "automate", "defer")
SCENARIOS = ("conservative", "central", "adverse")
EXAMPLE = ROOT / "forecast/examples/pilot.json"


def inputs(row, keys):
    check(type(row) is dict and row.keys() == set(keys.split()), "FIELDS")
    check(all(type(x) is int and 0 <= x <= 10**7 for x in row.values()), "UNITS")


def evaluate(volume, *, implementation_cents, unit_cents, gross_minutes, review_minutes,
             baseline_error_cents, residual_error_cents):
    """All inputs except implementation and volume are per case."""
    inputs(locals(), "volume implementation_cents unit_cents gross_minutes review_minutes "
           "baseline_error_cents residual_error_cents")
    unit = baseline_error_cents - residual_error_cents - unit_cents
    net = unit * volume - implementation_cents
    capacity = (gross_minutes - review_minutes) * volume
    # Minimum positive integer volume recovering setup. A zero-cost tie earns no return.
    threshold = None
    if unit > 0:
        threshold = max(1, (implementation_cents + unit - 1) // unit)
    elif unit == 0 and implementation_cents == 0:
        threshold = 1
    return dict(volume=volume, gross_minutes=gross_minutes * volume, review_minutes=review_minutes * volume,
                capacity_minutes=capacity, baseline_error_cents=baseline_error_cents * volume,
                residual_error_cents=residual_error_cents * volume, implementation_cents=implementation_cents,
                operating_cents=unit_cents * volume, contribution_cents_per_case=unit,
                break_even_cases=threshold, net_cash_cents=net,
                signal="REVIEW" if net > 0 and capacity >= 0 else "NO_INVESTMENT")


def compare(book, volume):
    check(type(book) is dict and book.keys() == {"schema", "options", "scenarios"}
          and book["schema"] == "fictional-pilot-cost/1"
          and type(book["options"]) is dict and book["options"].keys() == set(OPTIONS[:-1])
          and type(book["scenarios"]) is dict and book["scenarios"].keys() == set(SCENARIOS), "BOOK")
    results = {key: {} for key in OPTIONS}
    for name in SCENARIOS:
        stress = book["scenarios"][name]
        inputs(stress, "baseline_error_cents extra_error_cents extra_review_minutes lost_minutes")
        baseline = stress["baseline_error_cents"]
        for key, option in book["options"].items():
            inputs(option, "implementation_cents unit_cents gross_minutes review_minutes residual_error_cents")
            case = {**option, "baseline_error_cents": baseline}
            case["gross_minutes"] = max(0, option["gross_minutes"] - stress["lost_minutes"])
            case["review_minutes"] += stress["extra_review_minutes"]
            case["residual_error_cents"] += stress["extra_error_cents"]
            results[key][name] = evaluate(volume, **case)
        results["defer"][name] = evaluate(volume, implementation_cents=0, unit_cents=0,
                                          gross_minutes=0, review_minutes=0,
                                          baseline_error_cents=baseline, residual_error_cents=baseline)
    return dict(schema="pilot-cost/1", fictional=True, days=90, currency="USD", options=results,
                authority="none", external_actions=0)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--volume", type=int, required=True)
    parser.add_argument("--assumptions", type=Path, default=EXAMPLE)
    args = parser.parse_args()
    try:
        print(json.dumps(compare(json.loads(read(args.assumptions), object_pairs_hook=unique), args.volume), indent=2))
    except (OSError, ValueError, TypeError, RecursionError):
        parser.error("Check the fictional assumptions and 90-day case volume.")
