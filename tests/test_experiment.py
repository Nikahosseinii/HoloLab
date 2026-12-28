import unittest

from app.experiment import simulate


class ExperimentTests(unittest.TestCase):
    def test_repeatable_motion(self):
        self.assertEqual(simulate(), simulate())
        a = simulate(steps=10, seed=0)
        b = simulate(steps=1000, seed=0)
        c = simulate(steps=10, seed=999999)
        for policy in ("fixed", "adaptive"):
            self.assertEqual(a[policy]["errors"], b[policy]["errors"][:10])
            self.assertNotEqual(a[policy]["errors"], c[policy]["errors"])

    def test_fixed_policy_ignores_budget_but_records_overruns(self):
        tight = simulate(budget_kb=5)["fixed"]
        exact = simulate(budget_kb=24)["fixed"]
        self.assertEqual(tight["errors"], exact["errors"])
        self.assertEqual(tight["over_budget_rate"], 1)
        self.assertEqual(exact["over_budget_rate"], 0)
        self.assertEqual(exact["actions"], {"reuse": 0, "view": 120, "refresh": 0})

    def test_totals_can_be_reconstructed(self):
        for budget in (5, 23.9, 40, 64, 200):
            result = simulate(budget_kb=budget)
            for policy in ("fixed", "adaptive"):
                row = result[policy]
                counts = row["actions"]
                errors = row["errors"]
                self.assertEqual(len(errors), 120)
                self.assertTrue(all(0 <= e <= 1 for e in errors))
                self.assertEqual(sum(counts.values()), 120)
                size = counts["view"] * 24 + counts["refresh"] * 64
                over = (budget < 24) * counts["view"] + (budget < 64) * counts["refresh"]
                self.assertAlmostEqual(row["mean_kb"], size / 120)
                self.assertAlmostEqual(row["mean_error"], sum(errors) / 120)
                self.assertEqual(row["outage_rate"], sum(e > 0.05 for e in errors) / 120)
                self.assertEqual(row["over_budget_rate"], over / 120)

    def test_default_example(self):
        example = simulate()
        self.assertIn("Synthetic", example["note"])
        self.assertEqual(example["fixed"]["outage_rate"], 15 / 120)
        self.assertEqual(example["adaptive"]["actions"], {"reuse": 36, "view": 75, "refresh": 9})
        self.assertEqual(example["adaptive"]["outage_rate"], 4 / 120)
        self.assertEqual(example["adaptive"]["mean_kb"], 19.8)

    def test_invalid_inputs(self):
        for key, bad_values in {
            "steps": (9, 1001, 10.5, False),
            "seed": (-1, 1000000, True, 0.5),
            "budget_kb": (4.99, 201, float("nan"), float("inf"), "40"),
        }.items():
            for value in bad_values:
                with self.subTest(field=key, value=value), self.assertRaises(ValueError):
                    simulate(**{key: value})


if __name__ == "__main__":
    unittest.main()
