import copy
import json
from unittest.mock import patch

from django.db import DatabaseError
from django.test import SimpleTestCase
from rest_framework.test import APISimpleTestCase

from analytics import data_sources

FACTS = {
    "orders": {
        "order_rows": 99441, "distinct_orders": 99441, "customers": 96096,
        "first_order": "2016-09-04", "last_order": "2018-10-17",
        "delivered_orders": 96478, "delivered_revenue": 15422461.77,
        "customers_without_summary_row": 12,
    },
    "customer_table": {"rows": 94990},
    "segmentation": {
        "rows": 93358, "snapshot_dates": 1, "snapshot_date": "2018-09-01",
        "total_monetary": 15422461.77, "without_summary_row": 0,
    },
    "features": {
        "rows": 310870, "snapshots": 10, "first_snapshot": "2017-06-01",
        "last_snapshot": "2018-03-01", "duplicate_customer_snapshots": 0,
    },
}


def facts_with(**changes):
    """A copy of FACTS with some values changed, for example facts_with(orders__distinct_orders=5)."""
    facts = copy.deepcopy(FACTS)
    for path, value in changes.items():
        section, key = path.split("__", 1)
        facts[section][key] = value
    return facts


def statuses(facts):
    return {c["id"]: c["status"] for c in data_sources.build_checks(facts)}


class CheckTests(SimpleTestCase):
    def test_consistent_facts_pass_and_the_gap_is_informational(self):
        result = statuses(FACTS)
        self.assertEqual(len(result), 6)
        self.assertEqual(result["customers_without_summary_row"], "info")
        for check_id, status in result.items():
            if check_id != "customers_without_summary_row":
                self.assertEqual(status, "pass", check_id)

    def test_no_gap_passes_the_informational_check(self):
        self.assertEqual(statuses(facts_with(orders__customers_without_summary_row=0))["customers_without_summary_row"], "pass")

    def test_each_problem_fails_its_own_check(self):
        cases = {
            "one_row_per_order": facts_with(orders__distinct_orders=99000),
            "revenue_reconciles": facts_with(segmentation__total_monetary=15000000.0),
            "segmentation_single_snapshot": facts_with(segmentation__snapshot_dates=2),
            "segmentation_customers_in_summary": facts_with(segmentation__without_summary_row=3),
            "features_no_duplicates": facts_with(features__duplicate_customer_snapshots=5),
        }
        for check_id, facts in cases.items():
            with self.subTest(check=check_id):
                result = statuses(facts)
                self.assertEqual(result[check_id], "fail")
                self.assertEqual(sum(1 for s in result.values() if s == "fail"), 1)

    def test_revenue_tolerance_allows_rounding_but_not_a_real_gap(self):
        self.assertEqual(statuses(facts_with(segmentation__total_monetary=15422461.77 + 0.2))["revenue_reconciles"], "pass")
        self.assertEqual(statuses(facts_with(segmentation__total_monetary=15422461.77 + 5))["revenue_reconciles"], "fail")

    def test_summary_counts(self):
        checks = data_sources.build_checks(FACTS)
        self.assertEqual(data_sources.summarize(checks), {"pass": 5, "info": 1, "fail": 0})


class PanelTests(SimpleTestCase):
    def test_olist_panel_lists_four_tables_in_order(self):
        with patch("analytics.data_sources.collect_facts", return_value=FACTS):
            panel = data_sources.olist_panel()
        self.assertEqual([t["rows"] for t in panel["tables"]], [99441, 94990, 93358, 310870])
        self.assertEqual(panel["tables"][3]["snapshots"], 10)
        self.assertEqual(panel["customers"], 96096)
        self.assertEqual(panel["period"]["first_order"], "2016-09-04")

    def test_response_exposes_no_internal_names(self):
        with patch("analytics.data_sources.collect_facts", return_value=FACTS), \
             patch("analytics.data_sources.fetch_latest_refresh", return_value=None):
            text = json.dumps(data_sources.describe_data_sources())
        for forbidden in ("marts", "staging", "customer_rfm", "segmentation_features", "pit_features",
                          "orders_enriched", ".joblib", ".pkl", "/home/", "outputs/", "models/"):
            self.assertNotIn(forbidden, text, forbidden)

    def test_a_failing_panel_does_not_take_down_the_others(self):
        with patch("analytics.data_sources.collect_facts", side_effect=DatabaseError("boom")), \
             patch("analytics.data_sources.clv_data_panel", return_value={"ok": True}), \
             patch("analytics.data_sources.models_panel", return_value={"ok": True}), \
             patch("analytics.data_sources.fetch_latest_refresh", return_value=None):
            with self.assertLogs("analytics.services", level="ERROR"):
                result = data_sources.describe_data_sources()
        self.assertEqual(result["olist"], {"status": "unavailable", "data": None})
        self.assertEqual(result["quality"], {"status": "unavailable", "data": None})
        self.assertEqual(result["clv"]["status"], "available")
        self.assertEqual(result["models"]["status"], "available")
        self.assertEqual(result["freshness"]["status"], "available")
        self.assertFalse(result["freshness"]["data"]["recorded"])

    def test_models_panel_reads_the_real_artifacts(self):
        panel = data_sources.models_panel()
        self.assertEqual(len(panel["repeat_purchase"]["trained_on_snapshots"]), 10)
        self.assertEqual(panel["kmeans"]["clusters"], 4)
        self.assertEqual(panel["rfm"]["customers_fitted"], 93358)


class ViewTests(APISimpleTestCase):
    def test_endpoint_returns_the_payload(self):
        payload = {"olist": {"status": "available", "data": {}}}
        with patch("analytics.data_sources.describe_data_sources", return_value=payload):
            response = self.client.get("/api/analytics/data-sources/")
        self.assertEqual((response.status_code, response.data), (200, payload))
