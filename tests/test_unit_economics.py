import unittest

from ecomkit.unit_economics import UnitSettings, analyze, compute_product


class TestUnitEconomics(unittest.TestCase):
    def setUp(self):
        self.s = UnitSettings(vat_rate=21, payment_pct=2.9, payment_fixed=0.30,
                              platform_pct=1.0, target_margin_pct=15)

    def test_contribution_formula(self):
        r = compute_product({"sku": "A", "price": "29,95", "cogs": "8", "shipping_cost": "4.5",
                             "packaging_cost": "0.5", "return_rate": "5"}, self.s, 2)
        gross, net = 29.95, 29.95 / 1.21
        fees = gross * 0.029 + 0.30 + gross * 0.01
        contrib = 0.95 * (net - 8) - 4.5 - 0.5 - fees - 0.05 * 4.5
        self.assertAlmostEqual(r["contribution"], round(contrib, 2))
        self.assertAlmostEqual(r["break_even_roas"], round(gross / contrib, 2))
        target_cpa = contrib - 0.15 * net
        self.assertAlmostEqual(r["target_roas"], round(gross / target_cpa, 2))

    def test_status_with_actual_cpa(self):
        base = {"sku": "B", "price": "40", "cogs": "10", "shipping_cost": "4"}
        self.assertEqual(compute_product({**base, "actual_cpa": "50"}, self.s, 2)["status"], "PIERDE CON ADS")
        self.assertEqual(compute_product({**base, "actual_cpa": "2"}, self.s, 2)["status"], "EN OBJETIVO")

    def test_not_viable(self):
        r = compute_product({"sku": "C", "price": "10", "cogs": "9", "shipping_cost": "3"}, self.s, 2)
        self.assertEqual(r["status"], "NO VIABLE")
        self.assertIsNone(r["break_even_roas"])

    def test_blended_margin_weighted_by_units(self):
        rows = [{"sku": "A", "price": "100", "cogs": "0", "units": "1"},
                {"sku": "B", "price": "100", "cogs": "0", "units": "3"}]
        s = UnitSettings(vat_rate=0, payment_pct=0, payment_fixed=0)
        _, _, summary = analyze(["sku", "price", "cogs", "units"], rows, s)
        self.assertEqual(summary["blended_contribution_pct"], 100.0)
        self.assertEqual(summary["blended_break_even_roas"], 1.0)

    def test_invalid_rows_reported(self):
        rows = [{"sku": "X", "price": "0", "cogs": "1"}, {"sku": "Y", "price": "10", "cogs": "x"}]
        results, errors, _ = analyze(["sku", "price", "cogs"], rows, self.s)
        self.assertEqual(results, [])
        self.assertEqual(len(errors), 2)


if __name__ == "__main__":
    unittest.main()
