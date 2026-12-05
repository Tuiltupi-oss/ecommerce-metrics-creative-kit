import unittest
from pathlib import Path

from ecomkit.creatives import ScoringConfig, score_all
from ecomkit.io_utils import read_json
from ecomkit.report import creatives_markdown

ROOT = Path(__file__).resolve().parent.parent


def creative(cid, spend, purchases, revenue, freq=1.5, fmt="static", rubric=None, **extra):
    metrics = {"spend": spend, "impressions": 20000, "clicks": 400, "purchases": purchases,
               "revenue": revenue, "frequency": freq, **extra}
    return {"id": cid, "name": cid, "format": fmt, "metrics": metrics, "rubric": rubric or {}}


class TestCreatives(unittest.TestCase):
    def setUp(self):
        self.cfg = ScoringConfig(break_even_roas=2.0, target_cpa=20)

    def decisions(self, data):
        return {r["id"]: r["decision"] for r in score_all(data, self.cfg)["creatives"]}

    def test_decision_rules(self):
        data = {"creatives": [
            creative("scale", 100, 10, 300),               # ROAS 3.0 >= 2.4
            creative("refresh", 100, 10, 250, freq=4.0),   # rentable + fatiga
            creative("iterate", 100, 10, 180),             # ROAS 1.8 (90 %)
            creative("pause", 100, 10, 120),               # ROAS 1.2 (60 %)
            creative("test", 20, 1, 30),                   # pocas compras, poco gasto
            creative("kill", 50, 0, 0),                    # 0 compras tras 2.5 x CPA objetivo
        ]}
        d = self.decisions(data)
        self.assertEqual(d, {"scale": "ESCALAR", "refresh": "REFRESCAR", "iterate": "ITERAR",
                             "pause": "PAUSAR", "test": "TESTEAR MÁS", "kill": "PAUSAR"})

    def test_ctr_drop_triggers_fatigue(self):
        data = {"creatives": [creative("a", 100, 10, 300, ctr_first_period=2.0, ctr_last_period=1.2)]}
        r = score_all(data, self.cfg)["creatives"][0]
        self.assertEqual(r["decision"], "REFRESCAR")
        self.assertTrue(any("CTR" in f for f in r["fatigue"]))

    def test_relative_scores(self):
        data = {"creatives": [creative("a", 100, 10, 200), creative("b", 100, 10, 400)]}
        res = score_all(data, self.cfg)
        by_id = {r["id"]: r for r in res["creatives"]}
        self.assertEqual(by_id["a"]["scores"]["roas"], 50.0)   # igual al equilibrio
        self.assertEqual(by_id["b"]["scores"]["roas"], 100.0)  # el doble (tope)

    def test_rubric_and_actions(self):
        rub = {"hook": 1, "value_prop": 5, "social_proof": 5, "cta": 5, "format_fit": 5}
        r = score_all({"creatives": [creative("a", 100, 10, 300, rubric=rub)]}, self.cfg)["creatives"][0]
        self.assertEqual(r["rubric_score"], 80.0)
        self.assertTrue(any("Rúbrica: hook" in a for a in r["actions"]))

    def test_validation(self):
        with self.assertRaises(ValueError):
            score_all({"creatives": []}, self.cfg)
        res = score_all({"creatives": [creative("a", 100, 10, 300),
                                       creative("b", 100, 10, 300, rubric={"hook": 9}),
                                       creative("a", 1, 0, 0)]}, self.cfg)
        self.assertEqual(len(res["creatives"]), 1)
        self.assertEqual(len(res["errors"]), 2)

    def test_config_rejects_unknown_keys(self):
        with self.assertRaises(ValueError):
            ScoringConfig.from_dict({"brake_even_roas": 2})
        self.assertEqual(ScoringConfig.from_dict({"_nota": "x", "min_purchases": 5}).min_purchases, 5)

    def test_example_files_produce_all_decisions(self):
        cfg = ScoringConfig.from_dict(read_json(ROOT / "examples" / "scoring_config.json"))
        res = score_all(read_json(ROOT / "examples" / "creatives.json"), cfg)
        self.assertEqual({r["decision"] for r in res["creatives"]},
                         {"ESCALAR", "REFRESCAR", "ITERAR", "TESTEAR MÁS", "PAUSAR"})
        self.assertIn("## Ranking y decisión", creatives_markdown(res))


if __name__ == "__main__":
    unittest.main()
