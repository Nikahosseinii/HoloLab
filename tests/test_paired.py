import unittest
from decimal import Decimal
from io import StringIO
from pathlib import Path

from app.experiment import simulate
from app.paired import analyze, exact_mcnemar


HEADER = "step,fixed_error,adaptive_error\n"


class PairedTests(unittest.TestCase):
    def test_simulation_round_trip(self):
        run = simulate()
        pairs = zip(run["fixed"]["errors"], run["adaptive"]["errors"])
        rows = "".join(f"{i},{a},{b}\n" for i, (a, b) in enumerate(pairs))
        data = analyze(StringIO(HEADER + rows))
        for policy in ("fixed", "adaptive"):
            self.assertAlmostEqual(data[policy + "_mean"], run[policy]["mean_error"])
            self.assertEqual(data[policy + "_outage"], run[policy]["outage_rate"])

    def test_demo(self):
        demo = Path(__file__).resolve().parents[1] / "examples" / "paired_demo.csv"
        with demo.open() as file:
            data = analyze(file)
        self.assertEqual(data["n"], 8)
        self.assertAlmostEqual(data["fixed_mean"], 0.06)
        self.assertAlmostEqual(data["adaptive_mean"], 0.04)
        self.assertEqual(data["fixed_outage"], 5 / 8)
        self.assertEqual(data["adaptive_outage"], 2 / 8)
        self.assertEqual(data["change_pp"], -37.5)
        self.assertEqual((data["improved"], data["worsened"]), (4, 1))

    def test_equal_to_threshold_is_success(self):
        data = analyze(StringIO(HEADER + "1,0.050,0.051\n"))
        self.assertEqual(data["fixed_outage"], 0)
        self.assertEqual(data["adaptive_outage"], 1)
        self.assertEqual(data["change_pp"], 100)

    def test_exact_probability(self):
        self.assertEqual(exact_mcnemar(4, 1), Decimal("0.375"))
        self.assertEqual(exact_mcnemar(1, 4), Decimal("0.375"))
        self.assertEqual(exact_mcnemar(2, 2), 1)
        self.assertEqual(exact_mcnemar(0, 0), 1)
        self.assertGreater(exact_mcnemar(10000, 0), 0)

    def test_bad_input(self):
        for text in ("", "step,adaptive_error,fixed_error\n", HEADER,
                     HEADER + "1,0,1\n 1 ,1,0", HEADER + ",0,0", HEADER + "1,0",
                     HEADER + "1,0,0,2", HEADER + "1,0,", HEADER + "1,-1,0",
                     HEADER + "1,inf,0", HEADER + "1,0,nan"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                analyze(StringIO(text))

    def test_row_limit(self):
        data = HEADER + "".join(f"{i},0,0\n" for i in range(10000))
        self.assertEqual(analyze(StringIO(data))["n"], 10000)
        with self.assertRaisesRegex(ValueError, "Limit"):
            analyze(StringIO(data + "extra,0,0\n"))
