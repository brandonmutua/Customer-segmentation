from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.test import APISimpleTestCase

from customers.tests import CUSTOMER_ID, detail_payload
from predictions import services
from predictions.tests import IDS, SCORED

URL = f"/api/customers/{CUSTOMER_ID}/"
PREDICTIONS = {
    "snapshot_date": "2018-03-01",
    "logistic_score": 0.05, "logistic_percentile": 99.0,
    "lightgbm_score": 0.04, "lightgbm_percentile": 98.0,
    "snapshot_in_training_data": True,
    "note": "example",
}


class CustomerDetailPredictionTests(APISimpleTestCase):
    def fetch(self, **prediction_patch):
        with patch("customers.services.get_customer_detail", return_value=detail_payload()), \
             patch("segmentation.services.get_customer_rfm", return_value=None), \
             patch("segmentation.kmeans_service.get_customer_kmeans", return_value=None), \
             patch("predictions.services.get_customer_predictions", **prediction_patch):
            return self.client.get(URL)

    def test_available(self):
        response = self.fetch(return_value=PREDICTIONS)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["predictions_status"], "available")
        self.assertEqual(response.data["predictions"]["logistic_score"], 0.05)
        self.assertTrue(response.data["predictions"]["snapshot_in_training_data"])

    def test_not_in_snapshot(self):
        response = self.fetch(return_value=None)
        self.assertEqual(response.data["predictions_status"], "not_in_snapshot")
        self.assertIsNone(response.data["predictions"])

    def test_failure_is_reported_and_other_sections_survive(self):
        with self.assertLogs("customers.views", level="ERROR"):
            response = self.fetch(side_effect=services.PredictionsUnavailable("x"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["predictions_status"], "unavailable")
        self.assertEqual(response.data["rfm_status"], "not_in_snapshot")


class PredictionLookupTests(SimpleTestCase):
    def test_lookup_returns_both_models_and_flags_in_sample(self):
        with patch("predictions.services.resolve_snapshot", return_value="2018-03-01"), \
             patch("predictions.services.get_scored_snapshot", return_value=SCORED):
            result = services.get_customer_predictions(IDS[1])
        self.assertEqual(result["snapshot_date"], "2018-03-01")
        self.assertEqual(result["logistic_score"], 0.05)
        self.assertEqual(result["logistic_percentile"], 100.0)
        self.assertEqual(result["lightgbm_score"], 0.02)
        self.assertTrue(result["snapshot_in_training_data"])  # reads the real model card

    def test_unknown_customer_returns_none(self):
        with patch("predictions.services.resolve_snapshot", return_value="2018-03-01"), \
             patch("predictions.services.get_scored_snapshot", return_value=SCORED):
            self.assertIsNone(services.get_customer_predictions("f" * 32))
