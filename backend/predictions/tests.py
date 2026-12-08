from datetime import date
from unittest.mock import patch

import numpy as np
import pandas as pd
from django.test import SimpleTestCase
from rest_framework.test import APISimpleTestCase

from predictions import services

IDS = ["a" * 32, "b" * 32, "c" * 32]
NAN = np.nan


def sample_features() -> pd.DataFrame:
    """Three customers with realistic feature values, including structural missing values."""
    base = dict(
        order_days=1, n_orders=1, monetary=120.0, avg_order_value=120.0, total_items=1,
        recency_days=100, tenure_days=100, mean_gap_days=NAN, avg_freight=15.0,
        freight_ratio=0.1, avg_delivery_days=10.0, late_delivery_rate=0.0,
        avg_installments=2.0, credit_card_share=1.0, avg_review_score=5.0,
        low_review_share=0.0, n_reviews=1,
    )
    repeat = {**base, "order_days": 3, "n_orders": 4, "monetary": 900.0, "avg_order_value": 225.0,
              "total_items": 6, "recency_days": 20, "tenure_days": 300, "mean_gap_days": 40.0,
              "avg_freight": 30.0, "freight_ratio": 0.15, "avg_installments": 4.0,
              "credit_card_share": 0.5}
    missing = {**base, "monetary": 60.0, "avg_order_value": 60.0, "recency_days": 300,
               "avg_delivery_days": NAN, "late_delivery_rate": NAN, "avg_review_score": NAN,
               "low_review_share": NAN, "n_reviews": NAN}
    df = pd.DataFrame([base, repeat, missing]).astype(float)
    df.insert(0, "customer_unique_id", IDS)
    return df


SCORED = pd.DataFrame(
    {
        "customer_unique_id": IDS,
        "logistic_score": [0.02, 0.05, 0.02],
        "logistic_percentile": [33.33, 100.0, 66.67],
        "lightgbm_score": [0.01, 0.02, 0.03],
        "lightgbm_percentile": [33.33, 66.67, 100.0],
    }
)


class PredictionServiceTests(SimpleTestCase):
    def test_real_artifacts_load_and_validate(self):
        models = services.load_models()
        self.assertEqual(len(models["card"]["trained_on_snapshots"]), 10)

    def test_score_frame_scores_and_percentiles(self):
        out = services.score_frame(sample_features(), services.load_models())
        self.assertEqual(list(out["customer_unique_id"]), IDS)  # row order preserved
        for name in ("logistic", "lightgbm"):
            self.assertTrue(out[f"{name}_score"].between(0, 1).all())
            self.assertTrue((out[f"{name}_percentile"] > 0).all())
            self.assertTrue((out[f"{name}_percentile"] <= 100).all())

    def test_sort_descending_with_stable_tiebreak(self):
        with patch("predictions.services.get_scored_snapshot", return_value=SCORED):
            total, rows = services.list_predictions(
                snapshot="2018-03-01", limit=10, offset=0,
                sort_column="logistic_score", descending=True,
            )
        self.assertEqual(total, 3)
        # b is highest; a and c tie, so the customer id decides
        self.assertEqual([r["customer_unique_id"] for r in rows], [IDS[1], IDS[0], IDS[2]])

    def test_pagination(self):
        with patch("predictions.services.get_scored_snapshot", return_value=SCORED):
            total, rows = services.list_predictions(
                snapshot="2018-03-01", limit=1, offset=1,
                sort_column="logistic_score", descending=True,
            )
        self.assertEqual(total, 3)
        self.assertEqual([r["customer_unique_id"] for r in rows], [IDS[0]])

    def test_customer_filter(self):
        with patch("predictions.services.get_scored_snapshot", return_value=SCORED):
            total, rows = services.list_predictions(
                snapshot="2018-03-01", limit=10, offset=0, sort_column="customer_unique_id",
                descending=False, customer_id=IDS[2],
            )
        self.assertEqual(total, 1)
        self.assertEqual(rows[0]["customer_unique_id"], IDS[2])

    def test_unknown_sort_column_rejected(self):
        with self.assertRaises(ValueError):
            services.list_predictions(
                snapshot="2018-03-01", limit=1, offset=0,
                sort_column="monetary; drop table x", descending=False,
            )

    def test_performance_reads_recorded_results(self):
        payload = services.model_performance()
        by_model = {m["model"]: m for m in payload["metrics"]}
        self.assertEqual(len(by_model), 4)
        self.assertAlmostEqual(by_model["Logistic Regression"]["pr_auc"], 0.0341556, places=5)
        self.assertEqual(by_model["Logistic Regression"]["role"], "reference")
        self.assertEqual(by_model["LightGBM"]["role"], "challenger")
        self.assertIsNone(by_model["RFM rule"]["brier"])  # missing in the file, not invented
        self.assertEqual(len(payload["served_models"]["trained_on_snapshots"]), 10)


ROW = {
    "customer_unique_id": IDS[0], "logistic_score": 0.05, "logistic_percentile": 99.0,
    "lightgbm_score": 0.04, "lightgbm_percentile": 98.0,
}
META = {"snapshot_date": "2018-03-01", "customers_scored": 3}


class PredictionViewTests(APISimpleTestCase):
    def fetch(self, url):
        with patch("predictions.services.resolve_snapshot", return_value="2018-03-01"), \
             patch("predictions.services.list_predictions", return_value=(1, [ROW])), \
             patch("predictions.services.prediction_metadata", return_value=dict(META)):
            return self.client.get(url)

    def test_logistic_list(self):
        response = self.fetch("/api/predictions/repeat-purchase/")
        self.assertEqual(response.status_code, 200)
        row = response.data["results"][0]
        self.assertEqual((row["score"], row["percentile"]), (0.05, 99.0))
        self.assertNotIn("lightgbm_score", row)
        self.assertEqual(response.data["metadata"]["model"]["role"], "reference")

    def test_lightgbm_list(self):
        response = self.fetch("/api/predictions/challenger/")
        row = response.data["results"][0]
        self.assertEqual((row["score"], row["percentile"]), (0.04, 98.0))
        self.assertEqual(response.data["metadata"]["model"]["role"], "challenger")

    def test_compare_list(self):
        response = self.fetch("/api/predictions/compare/?ordering=-lightgbm_score")
        self.assertEqual(response.status_code, 200)
        row = response.data["results"][0]
        self.assertEqual(row["logistic_score"], 0.05)
        self.assertEqual(row["lightgbm_score"], 0.04)
        self.assertEqual(len(response.data["metadata"]["models"]), 2)

    def test_unknown_snapshot_returns_400_with_available_dates(self):
        error = services.SnapshotNotFound(["2018-03-01"])
        with patch("predictions.services.resolve_snapshot", side_effect=error):
            response = self.client.get("/api/predictions/repeat-purchase/?snapshot=2018-09-01")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["available_snapshots"], ["2018-03-01"])

    def test_invalid_query_params_return_400(self):
        for url in [
            "/api/predictions/repeat-purchase/?ordering=logistic_score",
            "/api/predictions/compare/?ordering=score",
            "/api/predictions/challenger/?customer_id=not-hex",
            "/api/predictions/challenger/?snapshot=yesterday",
            "/api/predictions/repeat-purchase/?limit=0",
        ]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 400)

    def test_unavailable_returns_503_without_leaking_details(self):
        with patch("predictions.services.resolve_snapshot", return_value="2018-03-01"), \
             patch("predictions.services.list_predictions",
                   side_effect=services.PredictionsUnavailable("secret path /models/x")):
            with self.assertLogs("predictions.views", level="ERROR"):
                response = self.client.get("/api/predictions/repeat-purchase/")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("secret", str(response.data))

    def test_models_endpoint(self):
        with patch("predictions.services.model_performance", return_value={"metrics": []}):
            response = self.client.get("/api/predictions/models/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"metrics": []})

    def test_models_endpoint_unavailable_returns_503(self):
        with patch("predictions.services.model_performance",
                   side_effect=services.PredictionsUnavailable("x")):
            with self.assertLogs("predictions.views", level="ERROR"):
                response = self.client.get("/api/predictions/models/")
        self.assertEqual(response.status_code, 503)
