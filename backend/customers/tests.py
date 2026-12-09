from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.db import DatabaseError
from rest_framework.test import APISimpleTestCase

from segmentation.services import RFMUnavailable

CUSTOMER_ID = "a" * 32


def profile_row():
    return {
        "customer_unique_id": CUSTOMER_ID,
        "first_order_date": date(2018, 5, 1),
        "last_order_date": date(2018, 5, 10),
        "frequency": 2,  # warehouse column; the API exposes it as order_count
        "monetary": Decimal("141.90"),
        "avg_order_value": Decimal("70.95"),
        "avg_review_score": Decimal("5.00"),
        "late_delivery_rate": Decimal("0.00"),
        "recency_days": 161,
    }


def detail_payload():
    return {
        "customer_unique_id": CUSTOMER_ID,
        "profile": profile_row(),
        "segmentation_inputs": None,
        "recent_orders": [],
    }


RFM_ROW = {
    "customer_unique_id": CUSTOMER_ID,
    "recency_days": 50,
    "frequency": 2,
    "monetary": 300.0,
    "r_score": 5,
    "f_score": 3,
    "m_score": 5,
    "segment": "Champions",
}


class CustomerListTests(APISimpleTestCase):
    def test_returns_paginated_payload_with_renamed_fields(self):
        with patch("customers.services.list_customers", return_value=(1, [profile_row()])):
            response = self.client.get("/api/customers/?limit=1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        row = response.data["results"][0]
        self.assertEqual(row["order_count"], 2)
        self.assertNotIn("frequency", row)
        self.assertEqual(row["monetary"], 141.9)  # a number, not the string "141.90"

    def test_rejects_old_ordering_name(self):
        response = self.client.get("/api/customers/?ordering=frequency")
        self.assertEqual(response.status_code, 400)

    def test_rejects_oversized_limit(self):
        response = self.client.get("/api/customers/?limit=9999")
        self.assertEqual(response.status_code, 400)

    def test_database_error_returns_503(self):
        with patch("customers.services.list_customers", side_effect=DatabaseError("boom")):
            with self.assertLogs("customers.views", level="ERROR"):
                response = self.client.get("/api/customers/")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("boom", str(response.data))  # internals are not leaked


class CustomerDetailTests(APISimpleTestCase):
    url = f"/api/customers/{CUSTOMER_ID}/"

    def setUp(self):
        # Every detail request also looks up the K-Means segment; stub it so no test hits a database.
        patcher = patch("segmentation.kmeans_service.get_customer_kmeans", return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)
        predictions = patch("predictions.services.get_customer_predictions", return_value=None)
        predictions.start()
        self.addCleanup(predictions.stop)

    def test_available_rfm(self):
        with patch("customers.services.get_customer_detail", return_value=detail_payload()), \
             patch("segmentation.services.get_customer_rfm", return_value=RFM_ROW):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["rfm_status"], "available")
        self.assertEqual(response.data["rfm"]["segment"], "Champions")
        self.assertEqual(response.data["profile"]["order_count"], 2)

    def test_customer_outside_snapshot(self):
        with patch("customers.services.get_customer_detail", return_value=detail_payload()), \
             patch("segmentation.services.get_customer_rfm", return_value=None):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["rfm_status"], "not_in_snapshot")
        self.assertIsNone(response.data["rfm"])

    def test_rfm_failure_is_reported_not_hidden(self):
        with patch("customers.services.get_customer_detail", return_value=detail_payload()), \
             patch("segmentation.services.get_customer_rfm", side_effect=RFMUnavailable("x")):
            with self.assertLogs("customers.views", level="ERROR"):
                response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)  # the profile still loads
        self.assertEqual(response.data["rfm_status"], "unavailable")

    def test_unknown_customer_returns_404(self):
        with patch("customers.services.get_customer_detail", return_value=None):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 404)

    def test_malformed_id_returns_404(self):
        response = self.client.get("/api/customers/not-a-valid-id/")
        self.assertEqual(response.status_code, 404)
