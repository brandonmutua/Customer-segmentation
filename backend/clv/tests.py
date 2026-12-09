from unittest.mock import patch

import numpy as np
import pandas as pd
from django.conf import settings
from django.test import SimpleTestCase
from rest_framework.test import APISimpleTestCase

from clv import services

CARD = {"customers_scored": 4, "data_end": "2011-12-09", "discount_annual_rate": 0.1}


def raw_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "customer_id": [1, 2, 3, 4],
            "frequency": [0.0, 2.0, 5.0, 1.0],
            "recency": [0.0, 100.0, 300.0, 50.0],
            "T": [200.0, 400.0, 500.0, 120.0],
            "monetary_value": [0.0, 50.0, 200.0, 80.0],
            "first_value": [30.0, 40.0, 150.0, 70.0],
            "spend": [35.0, 50.0, 200.0, 80.0],
            "p_alive": [0.5, 0.9, 0.99, 0.7],
            "days_since_last": [200.0, 300.0, 200.0, 70.0],
            "clv_6m": [10.0, 30.0, 120.0, 40.0],
            "clv_12m": [20.0, 60.0, 240.0, 80.0],
            "tier": ["Bottom 50%", "Bottom 50%", "Top 10%", "Next 40%"],
            "hist_revenue": [30.0, 150.0, 1150.0, 150.0],
        }
    )


def patched(raw: pd.DataFrame | None = None):
    frame = services.prepare_scores(raw_frame() if raw is None else raw, CARD)
    return patch("clv.services.load_scores", return_value=(frame, CARD))


class RealDataTests(SimpleTestCase):
    def test_scores_load_and_match_the_model_card(self):
        frame, card = services.load_scores()
        self.assertEqual(len(frame), card["customers_scored"])
        counts = frame["tier"].value_counts().to_dict()
        self.assertEqual(counts, {"Bottom 50%": 2919, "Next 40%": 2335, "Top 10%": 584})

    def test_saved_parameters_reproduce_stored_scores(self):
        from src import customer_value_clv as clv

        model, card = clv.load_clv_artifacts(settings.MODEL_DIR / "clv_card.json")
        scores = pd.read_csv(settings.OUTPUT_DIR / "clv_scores.csv").set_index("customer_id")
        needed = ["frequency", "recency", "T", "monetary_value", "first_value"]
        redo = clv.score_customer_days(model, card["spend_rule"], scores[needed])
        for column in ("spend", "p_alive", "clv_6m", "clv_12m"):
            self.assertLess(float(np.abs(redo[column] - scores[column]).max()), 1e-6, column)
        self.assertTrue((redo["tier"].astype(str) == scores["tier"].astype(str)).all())

    def test_holdout_figures_appear_in_the_summary_file(self):
        text = (settings.OUTPUT_DIR / "clv_summary.md").read_text(encoding="utf-8")
        h = services.HOLDOUT_EVALUATION
        for key in ("predicted_revenue", "actual_revenue", "total_error_pct", "mae",
                    "spearman", "top10_capture_pct"):
            self.assertIn(str(h[key]), text, key)
        self.assertIn(f"{h['customers']:,}", text)

    def test_summary_is_internally_consistent(self):
        summary = services.clv_summary()
        self.assertEqual(sum(t["customers"] for t in summary["tiers"]), summary["overall"]["customers"])
        self.assertAlmostEqual(sum(t["pct_of_total_clv_12m"] for t in summary["tiers"]), 100.0, delta=0.1)
        self.assertEqual([t["tier"] for t in summary["tiers"]], services.TIER_ORDER)


class ValidationTests(SimpleTestCase):
    def test_valid_frame_is_accepted(self):
        out = services.prepare_scores(raw_frame(), CARD)
        self.assertIn("repeat_purchase_days", out.columns)
        self.assertNotIn("frequency", out.columns)

    def test_rejects_problems(self):
        cases = {}
        duplicate = raw_frame(); duplicate.loc[1, "customer_id"] = 1
        cases["duplicate ids"] = duplicate
        missing = raw_frame(); missing.loc[0, "p_alive"] = np.nan
        cases["missing value"] = missing
        bad_p = raw_frame(); bad_p.loc[0, "p_alive"] = 1.5
        cases["probability above 1"] = bad_p
        negative = raw_frame(); negative.loc[0, "clv_12m"] = -1.0
        cases["negative clv"] = negative
        unordered = raw_frame(); unordered.loc[2, "clv_12m"] = 10.0
        cases["tiers not ordered by clv"] = unordered
        no_column = raw_frame().drop(columns=["tier"])
        cases["missing column"] = no_column
        for label, frame in cases.items():
            with self.subTest(label):
                with self.assertRaises(services.CLVUnavailable):
                    services.prepare_scores(frame, CARD)

    def test_rejects_row_count_that_disagrees_with_card(self):
        with self.assertRaises(services.CLVUnavailable):
            services.prepare_scores(raw_frame(), {**CARD, "customers_scored": 5})


class ListTests(SimpleTestCase):
    def test_sort_descending_and_pagination(self):
        with patched():
            total, rows = services.list_clv(limit=2, offset=1, sort_column="clv_12m", descending=True)
        self.assertEqual(total, 4)
        self.assertEqual([r["customer_id"] for r in rows], [4, 2])

    def test_ties_break_by_customer_id(self):
        raw = raw_frame(); raw["clv_12m"] = [60.0, 60.0, 240.0, 80.0]
        with patched(raw):
            _, rows = services.list_clv(limit=10, offset=0, sort_column="clv_12m", descending=True)
        self.assertEqual([r["customer_id"] for r in rows], [3, 4, 1, 2])

    def test_filters(self):
        with patched():
            total, rows = services.list_clv(
                limit=10, offset=0, sort_column="customer_id", descending=False, tier="Bottom 50%")
            self.assertEqual((total, [r["customer_id"] for r in rows]), (2, [1, 2]))
            total, rows = services.list_clv(
                limit=10, offset=0, sort_column="customer_id", descending=False, customer_id=3)
            self.assertEqual((total, rows[0]["tier"]), (1, "Top 10%"))

    def test_spend_basis_is_labelled(self):
        with patched():
            _, rows = services.list_clv(limit=10, offset=0, sort_column="customer_id", descending=False)
        by_id = {r["customer_id"]: r for r in rows}
        self.assertEqual(by_id[1]["spend_basis"], "estimated_from_first_purchase")
        self.assertEqual(by_id[2]["spend_basis"], "own_repeat_average")
        self.assertEqual(by_id[3]["repeat_purchase_days"], 5)

    def test_unknown_sort_column_rejected(self):
        with self.assertRaises(ValueError):
            services.list_clv(limit=1, offset=0, sort_column="tier; drop", descending=False)

    def test_summary_shares(self):
        with patched():
            summary = services.clv_summary()
        top = summary["tiers"][0]
        self.assertEqual((top["tier"], top["customers"]), ("Top 10%", 1))
        self.assertEqual(top["pct_of_total_clv_12m"], 60.0)  # 240 of 400
        self.assertEqual(summary["tiers"][2]["customers_without_repeat_purchases"], 1)
        self.assertEqual(summary["customers_without_repeat_purchases"], 1)


class ViewTests(APISimpleTestCase):
    ROW = {
        "customer_id": 12347, "tier": "Top 10%", "clv_6m": 1732.62, "clv_12m": 3349.36,
        "expected_order_value": 615.71, "spend_basis": "own_repeat_average", "p_alive": 0.9895,
        "repeat_purchase_days": 7, "days_since_last_purchase": 2, "customer_age_days": 404,
        "first_order_value": 611.53, "historical_revenue": 4921.53,
    }
    META = {"dataset": "Online Retail II (UK online retailer)"}

    def test_list(self):
        with patch("clv.services.list_clv", return_value=(1, [self.ROW])), \
             patch("clv.services.clv_metadata", return_value=self.META):
            response = self.client.get("/api/clv/?tier=Top%2010%25&limit=1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["spend_basis"], "own_repeat_average")
        self.assertIn("dataset", response.data["metadata"])

    def test_invalid_parameters_return_400(self):
        for url in ["/api/clv/?limit=0", "/api/clv/?tier=Nonsense", "/api/clv/?ordering=clv",
                    "/api/clv/?customer_id=abc", "/api/clv/?limit=9999"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 400)

    def test_unavailable_returns_503_without_leaking_details(self):
        with patch("clv.services.list_clv", side_effect=services.CLVUnavailable("path /secret")):
            with self.assertLogs("clv.views", level="ERROR"):
                response = self.client.get("/api/clv/")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("secret", str(response.data))

    def test_summary(self):
        with patch("clv.services.clv_summary", return_value={"tiers": []}):
            response = self.client.get("/api/clv/summary/")
        self.assertEqual((response.status_code, response.data), (200, {"tiers": []}))

    def test_summary_unavailable_returns_503(self):
        with patch("clv.services.clv_summary", side_effect=services.CLVUnavailable("x")):
            with self.assertLogs("clv.views", level="ERROR"):
                response = self.client.get("/api/clv/summary/")
        self.assertEqual(response.status_code, 503)
