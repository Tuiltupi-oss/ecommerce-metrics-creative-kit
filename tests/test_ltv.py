import unittest
from datetime import date

from ecomkit.ltv import LtvSettings, analyze

FIELDS = ["order_id", "customer_id", "order_date", "revenue"]


def o(oid, cid, d, rev):
    return dict(zip(FIELDS, [oid, cid, d, str(rev)]))


ROWS = [
    o("1", "A", "2026-01-10", 50), o("2", "A", "2026-02-15", 50),   # A repite
    o("3", "B", "2026-01-20", 100),
    o("4", "C", "2026-02-05", 40),
]


class TestLtv(unittest.TestCase):
    def test_summary(self):
        res = analyze(FIELDS, ROWS, LtvSettings(margin_pct=50, ad_spend=60))
        s = res["summary"]
        self.assertEqual(s["customers"], 3)
        self.assertEqual(s["orders"], 4)
        self.assertAlmostEqual(s["aov"], 60.0)
        self.assertAlmostEqual(s["repeat_rate_pct"], 33.3)
        self.assertAlmostEqual(s["historical_ltv"], round(240 / 3 * 0.5, 2))
        self.assertAlmostEqual(s["cac"], 20.0)
        self.assertAlmostEqual(s["ltv_cac"], 2.0)

    def test_cac_period_filter(self):
        s = LtvSettings(margin_pct=50, ad_spend=40, cac_from=date(2026, 2, 1), cac_to=date(2026, 2, 28))
        res = analyze(FIELDS, ROWS, s)
        self.assertEqual(res["summary"]["new_customers"], 1)  # solo C empezó en febrero
        self.assertEqual(res["summary"]["cac"], 40.0)

    def test_cohorts_cumulative_and_unobserved(self):
        res = analyze(FIELDS, ROWS, LtvSettings(margin_pct=50, max_months=3))
        jan = next(c for c in res["cohorts"] if c["cohort"] == "2026-01")
        self.assertEqual(jan["customers"], 2)
        self.assertEqual(jan["cumulative_rev_per_customer"], [75.0, 100.0, None])
        feb = next(c for c in res["cohorts"] if c["cohort"] == "2026-02")
        self.assertEqual(feb["cumulative_rev_per_customer"], [40.0, None, None])

    def test_duplicates_and_bad_dates(self):
        rows = ROWS + [o("1", "A", "2026-03-01", 10), o("9", "D", "03/01/2026", 10)]
        res = analyze(FIELDS, rows, LtvSettings())
        self.assertEqual(len(res["errors"]), 2)
        self.assertEqual(res["summary"]["orders"], 4)


if __name__ == "__main__":
    unittest.main()
