from unittest.mock import patch

import numpy as np
import pandas as pd
from django.test import SimpleTestCase
from rest_framework.test import APISimpleTestCase

from segmentation import kmeans_service
from segmentation.serializers import KMEANS_SEGMENT_NAMES

FEATURES = ["recency_days", "monetary", "avg_review_score", "avg_delivery_days", "avg_freight"]


class KMeansServiceTests(SimpleTestCase):
    def test_artifact_loads_and_names_match_serializer_choices(self):
        artifact = kmeans_service.load_artifact()
        self.assertEqual(sorted(artifact["cluster_names"].values()), sorted(KMEANS_SEGMENT_NAMES))
        self.assertEqual(artifact["feature_columns"], FEATURES)

    def test_predict_frame_handles_missing_values_and_flags_them(self):
        artifact = kmeans_service.load_artifact()
        df = pd.DataFrame(
            {
                "recency_days": [100.0, 300.0],
                "frequency": [1.0, 1.0],
                "monetary": [120.0, 80.0],
                "avg_review_score": [4.5, np.nan],
                "avg_delivery_days": [10.0, np.nan],
                "avg_freight": [20.0, 15.0],
            }
        )
        out = kmeans_service.predict_frame(df, artifact)
        self.assertEqual(list(out["has_imputed_inputs"]), [False, True])
        self.assertTrue(set(out["cluster"]).issubset({0, 1, 2, 3}))
        self.assertTrue(out["kmeans_segment"].isin(KMEANS_SEGMENT_NAMES).all())

    def test_records_replace_nan_with_none(self):
        row = {c: 1.0 for c in kmeans_service.OUTPUT_COLUMNS}
        row.update({"customer_unique_id": "x", "kmeans_segment": "s", "avg_review_score": np.nan})
        records = kmeans_service._records(pd.DataFrame([row]))
        self.assertIsNone(records[0]["avg_review_score"])
        self.assertEqual(records[0]["monetary"], 1.0)


class KMeansViewTests(APISimpleTestCase):
    ROW = {
        "customer_unique_id": "a" * 32, "cluster": 1, "kmeans_segment": "Older, low spend",
        "recency_days": 380.0, "frequency": 1.0, "monetary": 105.0,
        "avg_review_score": None, "avg_delivery_days": 12.0, "avg_freight": 17.0,
        "has_imputed_inputs": True,
    }
    META = {"snapshot_date": "2018-09-01", "customers_scored": 1}

    def test_list_returns_rows_with_nulls(self):
        with patch("segmentation.kmeans_service.list_kmeans_customers", return_value=(1, [self.ROW])), \
             patch("segmentation.kmeans_service.kmeans_metadata", return_value=self.META):
            response = self.client.get("/api/segmentation/kmeans/?segment=Older,%20low%20spend")
        self.assertEqual(response.status_code, 200)
        row = response.data["results"][0]
        self.assertEqual(row["segment"], "Older, low spend")
        self.assertEqual(row["purchase_days"], 1)
        self.assertIsNone(row["avg_review_score"])
        self.assertTrue(row["has_imputed_inputs"])

    def test_unknown_segment_returns_400(self):
        response = self.client.get("/api/segmentation/kmeans/?segment=Nonsense")
        self.assertEqual(response.status_code, 400)

    def test_summary_returns_payload(self):
        with patch("segmentation.kmeans_service.kmeans_summary", return_value={"clusters": []}):
            response = self.client.get("/api/segmentation/kmeans/summary/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"clusters": []})

    def test_summary_unavailable_returns_503(self):
        with patch("segmentation.kmeans_service.kmeans_summary",
                   side_effect=kmeans_service.KMeansUnavailable("x")):
            with self.assertLogs("segmentation.views", level="ERROR"):
                response = self.client.get("/api/segmentation/kmeans/summary/")
        self.assertEqual(response.status_code, 503)
