import json
from unittest.mock import patch

from django.db import DatabaseError
from django.test import SimpleTestCase

from analytics import data_sources
from analytics.test_data_sources import FACTS, facts_with

ENTRY = {
    "recorded_at": "2026-12-10T12:00:00+00:00",
    "note": "Recorded for data loaded earlier; the original load time was not captured",
    "orders_rows": 99441,
    "customer_summary_rows": 94990,
    "segmentation_rows": 93358,
    "feature_rows": 310870,
    "segmentation_snapshot_date": "2018-09-01",
    "last_feature_snapshot": "2018-03-01",
    "delivered_revenue": 15422461.77,
}


class BuildFreshnessTests(SimpleTestCase):
    def test_no_record_says_so(self):
        result = data_sources.build_freshness(None, FACTS)
        self.assertFalse(result["recorded"])
        self.assertIsNone(result["recorded_at"])
        self.assertIsNone(result["matches_current_data"])
        self.assertIn("No data refresh has been recorded", result["explanation"])

    def test_matching_record(self):
        result = data_sources.build_freshness(ENTRY, FACTS)
        self.assertTrue(result["recorded"])
        self.assertEqual(result["recorded_at"], ENTRY["recorded_at"])
        self.assertIs(result["matches_current_data"], True)
        self.assertEqual(result["differences"], [])
        self.assertEqual(result["recorded_figures"]["feature_rows"], 310870)

    def test_changed_counts_are_listed_in_plain_words(self):
        result = data_sources.build_freshness(ENTRY, facts_with(orders__order_rows=99999, features__rows=1))
        self.assertIs(result["matches_current_data"], False)
        self.assertEqual(result["differences"], ["orders", "repeat-purchase feature rows"])
        self.assertIn("orders, repeat-purchase feature rows", result["explanation"])

    def test_revenue_change_is_detected_but_rounding_is_not(self):
        changed = data_sources.build_freshness(ENTRY, facts_with(orders__delivered_revenue=15422461.77 + 10))
        self.assertEqual(changed["differences"], ["delivered revenue"])
        rounded = data_sources.build_freshness(ENTRY, facts_with(orders__delivered_revenue=15422461.77 + 0.004))
        self.assertIs(rounded["matches_current_data"], True)

    def test_record_without_live_figures_is_still_shown(self):
        result = data_sources.build_freshness(ENTRY, None)
        self.assertTrue(result["recorded"])
        self.assertIsNone(result["matches_current_data"])
        self.assertIn("could not be compared", result["explanation"])


class FetchTests(SimpleTestCase):
    def test_missing_table_means_no_record(self):
        with patch("analytics.data_sources._fetch", side_effect=[[{"present": False}]]) as fetch:
            self.assertIsNone(data_sources.fetch_latest_refresh())
        self.assertEqual(fetch.call_count, 1)  # the log table itself is never queried

    def test_newest_row_is_returned(self):
        with patch("analytics.data_sources._fetch", side_effect=[[{"present": True}], [ENTRY]]):
            self.assertEqual(data_sources.fetch_latest_refresh(), ENTRY)


class PanelTests(SimpleTestCase):
    def test_record_is_still_shown_when_live_counts_cannot_be_read(self):
        with patch("analytics.data_sources.fetch_latest_refresh", return_value=ENTRY), \
             patch("analytics.data_sources.collect_facts", side_effect=DatabaseError("boom")):
            with self.assertLogs("analytics.data_sources", level="WARNING"):
                result = data_sources.freshness_panel()
        self.assertTrue(result["recorded"])
        self.assertIsNone(result["matches_current_data"])

    def test_recorded_freshness_exposes_no_internal_names(self):
        with patch("analytics.data_sources.collect_facts", return_value=FACTS), \
             patch("analytics.data_sources.fetch_latest_refresh", return_value=ENTRY):
            result = data_sources.describe_data_sources()
        self.assertEqual(result["freshness"]["status"], "available")
        self.assertEqual(result["freshness"]["data"]["recorded_at"], ENTRY["recorded_at"])
        text = json.dumps(result)
        for forbidden in ("marts", "staging", "data_refresh_log", "customer_rfm", "segmentation_features",
                          "pit_features", "orders_enriched", ".joblib", ".pkl", "/home/", "outputs/", "models/"):
            self.assertNotIn(forbidden, text, forbidden)
