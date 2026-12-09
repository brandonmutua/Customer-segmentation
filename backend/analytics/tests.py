from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.db import DatabaseError
from django.test import SimpleTestCase
from rest_framework.test import APISimpleTestCase

from analytics import services
from segmentation.services import RFMUnavailable

SEGMENTS = [
    {"segment": "Champions", "customers": 10, "pct_customers": 1.0, "pct_value": 2.0,
     "avg_monetary": 370.0, "total_value": 3700.0},
    {"segment": "Lapsed high-value", "customers": 200, "pct_customers": 20.0, "pct_value": 40.0,
     "avg_monetary": 300.0, "total_value": 60000.0},
    {"segment": "Loyal customers", "customers": 0, "pct_customers": None, "pct_value": None,
     "avg_monetary": None, "total_value": None},
]
CLUSTERS = [
    {"cluster": 0, "segment": "Recent, small basket", "customers": 28602, "pct_customers": 30.64,
     "pct_value": 16.32, "avg_monetary": 88.01},
    {"cluster": 3, "segment": "High-spend, high-freight", "customers": 21157, "pct_customers": 22.66,
     "pct_value": 48.81, "avg_monetary": 355.81},
]
DELIVERY = [
    {"delivered_late": False, "orders": 88644, "reviewed_orders": 88163, "avg_review": 4.29},
    {"delivered_late": True, "orders": 7826, "reviewed_orders": 7661, "avg_review": 2.57},
]
COUNTS = {"customers": 96096, "two_plus_orders": 2997, "two_plus_purchase_days": 2149,
          "multi_order_same_day_only": 848}
MONTHS = services.month_rows([
    {"month": "2016-12-01", "orders": 1, "delivered_orders": 0, "delivered_revenue": None},
    {"month": "2017-01-01", "orders": 800, "delivered_orders": 750, "delivered_revenue": 138488.0},
    {"month": "2017-03-01", "orders": 2682, "delivered_orders": 2500, "delivered_revenue": 449864.0},
    {"month": "2018-09-01", "orders": 16, "delivered_orders": 10, "delivered_revenue": 4440.0},
])


class PlainTests(SimpleTestCase):
    def test_converts_database_types(self):
        self.assertEqual(services.plain(Decimal("1.50")), 1.5)
        self.assertIsInstance(services.plain(Decimal("1.50")), float)
        self.assertEqual(services.plain(date(2017, 1, 1)), "2017-01-01")
        self.assertIsNone(services.plain(None))
        self.assertEqual(services.plain(7), 7)


class MonthRowsTests(SimpleTestCase):
    def test_complete_month_threshold(self):
        raw = [
            {"month": "2017-01-01", "orders": 499, "delivered_orders": 1, "delivered_revenue": 1.0},
            {"month": "2017-02-01", "orders": 500, "delivered_orders": 1, "delivered_revenue": 1.0},
        ]
        self.assertEqual([m["complete_month"] for m in services.month_rows(raw)], [False, True])

    def test_month_label_and_missing_revenue(self):
        self.assertEqual(MONTHS[0]["month"], "2016-12")
        self.assertEqual(MONTHS[0]["delivered_revenue"], 0.0)  # no delivered orders that month


class InsightTests(SimpleTestCase):
    def test_rfm_concentration(self):
        insight = services.rfm_concentration(SEGMENTS)
        self.assertIn("Lapsed high-value customers are 20.0% of customers but 40.0% of delivered revenue",
                      insight["statement"])
        self.assertEqual([r["segment"] for r in insight["data"]], ["Lapsed high-value", "Champions"])

    def test_kmeans_concentration(self):
        insight = services.kmeans_concentration(CLUSTERS)
        self.assertIn("High-spend, high-freight customers are 22.7% of customers but 48.8%",
                      insight["statement"])
        self.assertEqual(insight["data"][0]["cluster"], 3)

    def test_delivery_insight(self):
        insight = services.delivery_insight(DELIVERY)
        self.assertIn("2.57", insight["statement"])
        self.assertIn("4.29", insight["statement"])
        self.assertIn("8.1%", insight["statement"])
        self.assertEqual(insight["data"]["late_share_pct"], 8.11)
        self.assertEqual(insight["data"]["late"]["reviewed_orders"], 7661)

    def test_delivery_insight_needs_both_groups(self):
        with self.assertRaises(services.AnalyticsUnavailable):
            services.delivery_insight(DELIVERY[:1])

    def test_repeat_insight(self):
        insight = services.repeat_insight(COUNTS)
        self.assertIn("2,149 of 96,096", insight["statement"])
        self.assertIn("2.24%", insight["statement"])
        self.assertIn("848", insight["statement"])
        self.assertEqual(insight["data"]["pct_2plus_orders"], 3.12)

    def test_trend_insight(self):
        insight = services.trend_insight(MONTHS)
        self.assertIn("run from 2017-01 to 2017-03", insight["statement"])
        self.assertIn("2017-03 with 2,682 orders", insight["statement"])
        self.assertEqual(len(insight["data"]["months"]), 4)  # sparse months stay in the data

    def test_trend_needs_a_complete_month(self):
        with self.assertRaises(services.AnalyticsUnavailable):
            services.trend_insight([MONTHS[0], MONTHS[3]])


class IsolationTests(SimpleTestCase):
    def test_overview_panel_failure_is_isolated(self):
        ok = {"fine": True}
        with patch("analytics.services.olist_totals", side_effect=DatabaseError("boom")), \
             patch("analytics.services.repeat_panel", return_value=ok), \
             patch("analytics.services.segmentation_panel", return_value=ok), \
             patch("analytics.services.prediction_panel", return_value=ok), \
             patch("analytics.services.clv_panel", return_value=ok):
            with self.assertLogs("analytics.services", level="ERROR"):
                result = services.overview()
        self.assertEqual(result["olist"], {"status": "unavailable", "data": None})
        self.assertEqual(result["clv"], {"status": "available", "data": ok})
        self.assertEqual(result["segmentation"]["status"], "available")

    def test_insight_failure_is_isolated(self):
        with patch("segmentation.services.rfm_summary", side_effect=RFMUnavailable("x")), \
             patch("segmentation.kmeans_service.kmeans_summary", return_value={"clusters": CLUSTERS}), \
             patch("analytics.services.delivery_review_rows", return_value=DELIVERY), \
             patch("analytics.services.repeat_counts", return_value=COUNTS), \
             patch("analytics.services.monthly_trend", return_value=MONTHS):
            with self.assertLogs("analytics.services", level="ERROR"):
                result = services.customer_insights()
        by_id = {i["id"]: i for i in result["insights"]}
        self.assertEqual(by_id["rfm_value_concentration"],
                         {"id": "rfm_value_concentration", "status": "unavailable"})
        for insight_id in ("kmeans_value_concentration", "delivery_and_reviews",
                           "repeat_buying", "monthly_trend"):
            self.assertEqual(by_id[insight_id]["status"], "available", insight_id)
        self.assertEqual(len(result["insights"]), 5)


class ViewTests(APISimpleTestCase):
    def test_overview(self):
        payload = {"olist": {"status": "available", "data": {"customers": 1}}}
        with patch("analytics.services.overview", return_value=payload):
            response = self.client.get("/api/analytics/overview/")
        self.assertEqual((response.status_code, response.data), (200, payload))

    def test_customer_insights(self):
        payload = {"insights": [], "notes": []}
        with patch("analytics.services.customer_insights", return_value=payload):
            response = self.client.get("/api/analytics/customer-insights/")
        self.assertEqual((response.status_code, response.data), (200, payload))
