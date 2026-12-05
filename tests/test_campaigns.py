import unittest

from ecomkit.campaigns import CampaignSettings, analyze

FIELDS = ["campaign", "channel", "spend", "impressions", "clicks", "purchases", "revenue"]


def row(name, channel, spend, purchases, revenue, impressions=10000, clicks=200):
    return dict(zip(FIELDS, [name, channel, str(spend), str(impressions), str(clicks),
                             str(purchases), str(revenue)]))


class TestCampaigns(unittest.TestCase):
    def setUp(self):
        self.s = CampaignSettings(margin_pct=25, min_purchases=5)  # equilibrio = ROAS 4

    def decision(self, res, name):
        return next(c for c in res["campaigns"] if c["campaign"] == name)["decision"]

    def test_profit_and_poas(self):
        res = analyze(FIELDS, [row("A", "Meta", 100, 10, 500)], self.s)
        c = res["campaigns"][0]
        self.assertAlmostEqual(c["contribution"], 125)
        self.assertAlmostEqual(c["profit"], 25)
        self.assertAlmostEqual(c["poas"], 1.25)
        self.assertEqual(res["break_even_roas"], 4.0)

    def test_decisions(self):
        rows = [row("escalar", "Meta", 100, 10, 500),     # ROAS 5 >= 4.8
                row("mantener", "Meta", 100, 10, 420),    # ROAS 4.2
                row("optimizar", "Google", 100, 10, 350), # ROAS 3.5 (87 %)
                row("pausar", "Google", 100, 10, 200),    # ROAS 2
                row("pocos", "TikTok", 10, 1, 40)]        # 1 compra, poco gasto
        res = analyze(FIELDS, rows, self.s)
        self.assertEqual(self.decision(res, "escalar"), "ESCALAR")
        self.assertEqual(self.decision(res, "mantener"), "MANTENER")
        self.assertEqual(self.decision(res, "optimizar"), "OPTIMIZAR")
        self.assertEqual(self.decision(res, "pausar"), "PAUSAR")
        self.assertEqual(self.decision(res, "pocos"), "DATOS INSUFICIENTES")

    def test_pause_when_spent_without_sales(self):
        rows = [row("base", "Meta", 100, 20, 1000),       # AOV 50 -> CPA equilibrio 12.5
                row("quema", "TikTok", 80, 1, 30)]        # 80 >= 12.5 * 5
        res = analyze(FIELDS, rows, self.s)
        self.assertEqual(self.decision(res, "quema"), "PAUSAR")

    def test_channels_aggregate(self):
        res = analyze(FIELDS, [row("a", "Meta", 100, 10, 500), row("b", "Meta", 50, 5, 100)], self.s)
        self.assertEqual(len(res["channels"]), 1)
        self.assertAlmostEqual(res["channels"][0]["spend"], 150)

    def test_invalid_margin(self):
        with self.assertRaises(ValueError):
            analyze(FIELDS, [], CampaignSettings(margin_pct=0))


if __name__ == "__main__":
    unittest.main()
