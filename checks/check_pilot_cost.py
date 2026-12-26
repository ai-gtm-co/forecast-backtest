"""Check whole-case break-even and the separation of minutes from cents."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pilot_cost import EXAMPLE, OPTIONS, SCENARIOS, compare, evaluate


def case(volume, **changes):
    row = dict(implementation_cents=100, baseline_error_cents=13, residual_error_cents=2,
               unit_cents=1, gross_minutes=3, review_minutes=2)
    return evaluate(volume, **(row | changes))


class Cost(unittest.TestCase):
    def test_threshold(self):
        for fixed in (0, 1, 99, 100, 101, 10_000_000):
            for margin in (-3, 0, 1, 3, 10, 11):
                args = dict(implementation_cents=fixed, baseline_error_cents=margin+3)
                threshold = case(1, **args)["break_even_cases"]
                if margin < 0 or margin == 0 and fixed:
                    self.assertIsNone(threshold)
                else:
                    self.assertGreaterEqual(case(threshold, **args)["net_cash_cents"], 0)
                    if threshold > 1:
                        self.assertLess(case(threshold-1, **args)["net_cash_cents"], 0)
        self.assertEqual(case(10)["signal"], "NO_INVESTMENT")
        self.assertEqual(case(0)["net_cash_cents"], -100)

    def test_minutes_never_create_cash(self):
        normal, loaded = case(11), case(11, review_minutes=4)
        self.assertEqual(normal["net_cash_cents"], loaded["net_cash_cents"])
        self.assertEqual((normal["capacity_minutes"], loaded["capacity_minutes"]), (11, -11))
        self.assertEqual((normal["signal"], loaded["signal"]), ("REVIEW", "NO_INVESTMENT"))
        self.assertLess(case(9, gross_minutes=999)["net_cash_cents"], 0)

    def test_book(self):
        result = compare(json.loads(EXAMPLE.read_bytes()), 240)["options"]
        self.assertEqual(set(result), set(OPTIONS))
        for rows in result.values():
            self.assertEqual(set(rows), set(SCENARIOS))
        self.assertEqual([r["break_even_cases"] for r in result["assist"].values()], [198, 124, None])
        self.assertEqual([r["net_cash_cents"] for r in result["assist"].values()], [1820, 8060, -10180])
        self.assertTrue(all(r["net_cash_cents"] == r["capacity_minutes"] == 0 for r in result["defer"].values()))

    def test_invalid(self):
        for value in (-1, False, "0", 0.5, 10**7+1):
            with self.assertRaises(ValueError):
                case(value)
            with self.assertRaises(ValueError):
                case(100, review_minutes=value)
        book = json.loads(EXAMPLE.read_bytes())
        del book["scenarios"]["adverse"]
        with self.assertRaises(ValueError):
            compare(book, 240)


if __name__ == "__main__":
    unittest.main()
