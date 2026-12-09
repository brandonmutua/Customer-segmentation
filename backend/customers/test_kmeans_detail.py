from unittest.mock import patch

from rest_framework.test import APISimpleTestCase

from customers.tests import CUSTOMER_ID, detail_payload
from segmentation.kmeans_service import KMeansUnavailable

URL = f"/api/customers/{CUSTOMER_ID}/"
KMEANS_ROW = {
    "customer_unique_id": CUSTOMER_ID, "cluster": 3, "kmeans_segment": "High-spend, high-freight",
    "recency_days": 190.0, "frequency": 1.0, "monetary": 355.0, "avg_review_score": None,
    "avg_delivery_days": 14.0, "avg_freight": 41.0, "has_imputed_inputs": True,
}


class CustomerDetailKMeansTests(APISimpleTestCase):
    def fetch(self, **kmeans_patch):
        with patch("customers.services.get_customer_detail", return_value=detail_payload()), \
             patch("segmentation.services.get_customer_rfm", return_value=None), \
             patch("segmentation.kmeans_service.get_customer_kmeans", **kmeans_patch), \
             patch("predictions.services.get_customer_predictions", return_value=None):
            return self.client.get(URL)

    def test_available(self):
        response = self.fetch(return_value=KMEANS_ROW)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["kmeans_status"], "available")
        self.assertEqual(response.data["kmeans"]["segment"], "High-spend, high-freight")

    def test_not_in_snapshot(self):
        response = self.fetch(return_value=None)
        self.assertEqual(response.data["kmeans_status"], "not_in_snapshot")
        self.assertIsNone(response.data["kmeans"])

    def test_failure_is_reported_and_rfm_is_unaffected(self):
        with self.assertLogs("customers.views", level="ERROR"):
            response = self.fetch(side_effect=KMeansUnavailable("x"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["kmeans_status"], "unavailable")
        self.assertEqual(response.data["rfm_status"], "not_in_snapshot")
