import json
from datetime import date
from unittest.mock import patch

import pandas as pd
from django.db import DatabaseError
from django.test import SimpleTestCase
from rest_framework.test import APISimpleTestCase

from analytics import retention
from predictions.services import PredictionsUnavailable
from segmentation.services import RFMUnavailable
from src.customer_value_rfm import SEGMENT_ORDER

SEGMENTS = pd.DataFrame(
    {
        "customer_unique_id": ["a1", "a2", "a3", "a4", "a5", "a6"],
        "segment": [
            "At-risk customers", "At-risk customers", "Lapsed high-value",
            "Lapsed high-value", "Champions", "New customers",
        ],
    }
)
SCORES = pd.DataFrame(
    {
        "customer_unique_id": ["a1", "a2", "a3", "x9"],
        "logistic_score": [0.1, 0.3, 0.05, 0.02],
        "logistic_percentile": [90.0, 100.0, 70.0, 10.0],
        "lightgbm_score": [0.2, 0.4, 0.06, 0.03],
        "lightgbm_percentile": [80.0, 95.0, 60.0, 20.0],
    }
)


def build(**overrides):
    args = dict(
        rfm_date="2018-09-01", frequency_definition="distinct purchase days", score_date="2018-03-01",
        in_sample=True, in_sample_warning="These scores are in-sample.", score_note="Scores rank customers.",
    )
    args.update(overrides)
    return retention.build_summary(SEGMENTS, SCORES, **args)


def row(result, name):
    return next(r for r in result["segments"] if r["segment"] == name)


class SegmentRowTests(SimpleTestCase):
    def test_rows_follow_the_project_segment_order(self):
        self.assertEqual([r["segment"] for r in build()["segments"]], SEGMENT_ORDER)

    def test_only_the_two_rule_segments_need_attention(self):
        flagged = [r["segment"] for r in build()["segments"] if r["needs_attention"]]
        self.assertEqual(flagged, ["At-risk customers", "Lapsed high-value"])
        self.assertIsNotNone(row(build(), "At-risk customers")["attention_description"])
        self.assertIsNone(row(build(), "Champions")["attention_description"])

    def test_counts_and_coverage(self):
        result = build()
        self.assertEqual(
            [(r["customers"], r["customers_with_scores"], r["coverage_pct"])
             for r in (row(result, "At-risk customers"), row(result, "Lapsed high-value"), row(result, "Champions"))],
            [(2, 2, 100.0), (2, 1, 50.0), (1, 0, 0.0)],
        )

    def test_empty_segment_has_no_coverage_and_no_statistics(self):
        loyal = row(build(), "Loyal customers")
        self.assertEqual((loyal["customers"], loyal["customers_with_scores"], loyal["coverage_pct"]), (0, 0, None))
        self.assertEqual(loyal["logistic"], {"median_score": None, "mean_score": None, "mean_percentile": None})

    def test_segment_without_scores_has_null_statistics_not_zero(self):
        champions = row(build(), "Champions")
        self.assertIsNone(champions["logistic"]["mean_score"])
        self.assertIsNone(champions["lightgbm"]["mean_percentile"])

    def test_statistics(self):
        at_risk = row(build(), "At-risk customers")
        self.assertEqual(at_risk["logistic"], {"median_score": 0.2, "mean_score": 0.2, "mean_percentile": 95.0})
        self.assertEqual(at_risk["lightgbm"], {"median_score": 0.3, "mean_score": 0.3, "mean_percentile": 87.5})
        self.assertEqual(row(build(), "Lapsed high-value")["logistic"]["median_score"], 0.05)

    def test_a_scoreless_customer_does_not_pull_a_segment_toward_zero(self):
        # Lapsed high-value has 2 customers but only one score, so its average is that score, not half of it.
        self.assertEqual(row(build(), "Lapsed high-value")["logistic"]["mean_score"], 0.05)


class CoverageAndNotesTests(SimpleTestCase):
    def test_totals(self):
        self.assertEqual(
            build()["coverage"], {"segmented_customers": 6, "with_scores": 3, "scored_not_in_segmentation": 1}
        )

    def test_both_reference_dates_are_returned(self):
        result = build()
        self.assertEqual((result["rfm"]["snapshot_date"], result["scores"]["snapshot_date"]), ("2018-09-01", "2018-03-01"))

    def test_note_says_the_window_has_passed(self):
        text = " ".join(build()["notes"])
        self.assertIn("had already passed by 2018-09-01", text)
        self.assertIn("after the scores were computed", text)

    def test_note_when_the_window_is_not_complete(self):
        text = " ".join(build(rfm_date="2018-06-01")["notes"])
        self.assertIn("not complete by 2018-06-01", text)
        self.assertNotIn("had already passed", text)

    def test_in_sample_warning_is_included_only_for_in_sample_scores(self):
        self.assertIn("These scores are in-sample.", build()["notes"])
        self.assertEqual(build()["scores"]["in_sample_warning"], "These scores are in-sample.")
        clean = build(in_sample=False)
        self.assertNotIn("These scores are in-sample.", clean["notes"])
        self.assertIsNone(clean["scores"]["in_sample_warning"])

    def test_the_attention_rule_is_stated(self):
        self.assertIn("At-risk customers", build()["attention_rule"])
        self.assertIn("not by a model", build()["attention_rule"])

    def test_response_exposes_no_internal_names(self):
        text = json.dumps(build())
        for forbidden in ("marts", "staging", "customer_rfm", "segmentation_features", "pit_features",
                          ".joblib", ".pkl", "/home/", "outputs/", "models/"):
            self.assertNotIn(forbidden, text, forbidden)


class WiringTests(SimpleTestCase):
    def test_retention_summary_is_built_from_the_cached_tables(self):
        meta = {
            "snapshot_date": "2018-03-01", "snapshot_in_training_data": True,
            "in_sample_warning": "In-sample.", "note": "Scores rank customers.",
        }
        with patch.dict("analytics.services._cache", {}, clear=True), \
             patch("segmentation.services.get_scored_customers", return_value=SEGMENTS), \
             patch("segmentation.services.rfm_metadata",
                   return_value={"snapshot_date": date(2018, 9, 1), "frequency_definition": "distinct purchase days"}), \
             patch("predictions.services.resolve_snapshot", return_value="2018-03-01"), \
             patch("predictions.services.get_scored_snapshot", return_value=SCORES), \
             patch("predictions.services.prediction_metadata", return_value=meta):
            result = retention.retention_summary()
        self.assertEqual(result["rfm"]["snapshot_date"], "2018-09-01")  # a date object becomes ISO text
        self.assertEqual(result["coverage"]["with_scores"], 3)


class ViewTests(APISimpleTestCase):
    def test_endpoint_returns_the_summary(self):
        with patch("analytics.retention.retention_summary", return_value={"segments": []}):
            response = self.client.get("/api/analytics/retention-summary/")
        self.assertEqual((response.status_code, response.data), (200, {"segments": []}))

    def test_failures_return_503_without_details(self):
        for error in (DatabaseError("boom"), RFMUnavailable("secret path"), PredictionsUnavailable("secret path")):
            with self.subTest(error=type(error).__name__):
                with patch("analytics.retention.retention_summary", side_effect=error):
                    with self.assertLogs("analytics.views", level="ERROR"):
                        response = self.client.get("/api/analytics/retention-summary/")
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.data["code"], "service_unavailable")
                self.assertNotIn("secret", str(response.data))
