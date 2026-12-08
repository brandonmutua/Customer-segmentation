from unittest.mock import patch

import numpy as np
import pandas as pd
from django.test import SimpleTestCase
from rest_framework.test import APISimpleTestCase

from segmentation import services
from src.customer_value_rfm import SEGMENT_ORDER

# Same boundaries as production_rfm_segmentation.joblib
ARTIFACT = {
    "recency_bins": [-np.inf, 95, 180, 271, 385, np.inf],
    "recency_labels": [5, 4, 3, 2, 1],
    "monetary_bins": [-np.inf, 55.26, 87.36, 132.692, 208.55, np.inf],
    "monetary_labels": [1, 2, 3, 4, 5],
    "frequency_rule": {"score_5_min_order_days": 3, "score_3_order_days": 2, "default_score": 1},
}


def frame(rows):
    return pd.DataFrame(rows, columns=["recency_days", "frequency", "monetary"]).astype(float)


class ScoreFrameTests(SimpleTestCase):
    def test_recency_score_boundaries(self):
        recency = [3, 95, 96, 180, 181, 271, 272, 385, 386, 716]
        out = services.score_frame(frame([(r, 1, 100) for r in recency]), ARTIFACT)
        self.assertEqual(list(out["r_score"]), [5, 5, 4, 4, 3, 3, 2, 2, 1, 1])

    def test_monetary_score_boundaries(self):
        money = [0, 55.26, 55.27, 87.36, 87.37, 132.69, 132.70, 208.55, 208.56, 13664.08]
        out = services.score_frame(frame([(100, 1, m) for m in money]), ARTIFACT)
        self.assertEqual(list(out["m_score"]), [1, 1, 2, 2, 3, 3, 4, 4, 5, 5])

    def test_frequency_rule_uses_purchase_days(self):
        out = services.score_frame(frame([(100, f, 100) for f in (1, 2, 3, 15)]), ARTIFACT)
        self.assertEqual(list(out["f_score"]), [1, 3, 5, 5])

    def test_each_segment_rule(self):
        cases = [
            (50, 2, 300, "Champions"),
            (200, 2, 10, "Loyal customers"),
            (380, 2, 10, "At-risk customers"),
            (50, 1, 300, "Potential loyalists"),
            (50, 1, 10, "New customers"),
            (300, 1, 300, "Lapsed high-value"),
            (300, 1, 10, "Low-value or inactive"),
        ]
        out = services.score_frame(frame([c[:3] for c in cases]), ARTIFACT)
        self.assertEqual(list(out["segment"]), [c[3] for c in cases])

    def test_real_artifact_loads_and_matches_source_code(self):
        artifact = services.load_artifact()
        self.assertEqual(list(artifact["segment_order"]), SEGMENT_ORDER)


class RFMViewTests(APISimpleTestCase):
    ROW = {
        "customer_unique_id": "a" * 32, "recency_days": 50, "frequency": 2,
        "monetary": 300.0, "r_score": 5, "f_score": 3, "m_score": 5, "segment": "Champions",
    }
    META = {"snapshot_date": "2018-09-01", "customers_scored": 1}

    def test_list_returns_metadata_and_purchase_days(self):
        with patch("segmentation.services.list_rfm_customers", return_value=(1, [self.ROW])), \
             patch("segmentation.services.rfm_metadata", return_value=self.META):
            response = self.client.get("/api/segmentation/rfm/?segment=Champions")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["metadata"]["snapshot_date"], "2018-09-01")
        self.assertEqual(response.data["results"][0]["purchase_days"], 2)

    def test_unknown_segment_returns_400(self):
        response = self.client.get("/api/segmentation/rfm/?segment=Nonsense")
        self.assertEqual(response.status_code, 400)

    def test_summary_returns_payload(self):
        with patch("segmentation.services.rfm_summary", return_value={"segments": []}):
            response = self.client.get("/api/segmentation/rfm/summary/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"segments": []})

    def test_summary_unavailable_returns_503(self):
        with patch("segmentation.services.rfm_summary", side_effect=services.RFMUnavailable("x")):
            with self.assertLogs("segmentation.views", level="ERROR"):
                response = self.client.get("/api/segmentation/rfm/summary/")
        self.assertEqual(response.status_code, 503)
