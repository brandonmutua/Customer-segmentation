import json
from unittest.mock import patch

from django.db import DatabaseError
from django.test import SimpleTestCase
from rest_framework.test import APISimpleTestCase

from analytics import cohorts
from analytics.services import AnalyticsUnavailable


def month(label, complete):
    return {
        "month": label, "orders": 600 if complete else 10, "delivered_orders": 500,
        "delivered_revenue": 1.0, "complete_month": complete,
    }


MONTHS = [month("2016-12", False), month("2017-01", True), month("2017-02", True),
          month("2017-03", True), month("2017-04", False)]
ACTIVITY = [
    {"cohort": "2016-12-01", "k": 0, "customers": 4},
    {"cohort": "2017-01-01", "k": 0, "customers": 100},
    {"cohort": "2017-01-01", "k": 1, "customers": 3},
    {"cohort": "2017-01-01", "k": 2, "customers": 2},
    {"cohort": "2017-01-01", "k": 3, "customers": 9},  # 2017-04 is not a complete month
    {"cohort": "2017-02-01", "k": 0, "customers": 50},
    {"cohort": "2017-02-01", "k": 1, "customers": 1},
    {"cohort": "2017-04-01", "k": 0, "customers": 5},  # first ordered after the last complete month
]
RETURNS = [
    {"cohort": "2017-01-01", "first_return": 1, "customers": 3},
    {"cohort": "2017-01-01", "first_return": 2, "customers": 2},
    {"cohort": "2017-01-01", "first_return": 3, "customers": 9},
    {"cohort": "2017-02-01", "first_return": 1, "customers": 1},
]


def build():
    return cohorts.build_cohorts(ACTIVITY, RETURNS, MONTHS)


def cohort(result, label):
    return next(c for c in result["cohorts"] if c["cohort_month"] == label)


class BuildTests(SimpleTestCase):
    def test_last_complete_month_and_which_cohorts_are_kept(self):
        result = build()
        self.assertEqual(result["last_complete_month"], "2017-03")
        self.assertEqual([c["cohort_month"] for c in result["cohorts"]], ["2016-12", "2017-01", "2017-02"])
        self.assertEqual(result["totals"]["customers_in_later_cohorts"], 5)

    def test_only_observable_offsets_are_reported(self):
        result = build()
        self.assertEqual([len(c["months"]) for c in result["cohorts"]], [3, 2, 1])
        self.assertEqual([m["offset"] for m in cohort(result, "2017-01")["months"]], [1, 2])

    def test_active_and_cumulative_counts(self):
        months = cohort(build(), "2017-01")["months"]
        self.assertEqual(
            [(m["active_customers"], m["active_pct"], m["returned_by_customers"], m["returned_by_pct"]) for m in months],
            [(3, 3.0, 3, 3.0), (2, 2.0, 5, 5.0)],
        )

    def test_a_return_after_the_last_complete_month_is_ignored(self):
        # 9 customers first returned in 2017-04 (offset 3), which is not complete, so they do not count.
        self.assertEqual(cohort(build(), "2017-01")["months"][-1]["returned_by_customers"], 5)

    def test_an_unobserved_return_is_zero_only_when_the_month_was_observed(self):
        months = cohort(build(), "2016-12")["months"]  # complete months exist after it, and nobody came back
        self.assertEqual([m["active_customers"] for m in months], [0, 0, 0])

    def test_incomplete_cohorts_are_flagged(self):
        result = build()
        self.assertFalse(cohort(result, "2016-12")["complete_cohort"])
        self.assertTrue(cohort(result, "2017-01")["complete_cohort"])

    def test_overall_uses_only_complete_cohorts_that_can_be_observed(self):
        overall = build()["overall"]
        self.assertEqual(
            overall,
            [
                {"offset": 1, "cohorts": 2, "customers": 150, "active_pct": 2.67, "returned_by_pct": 2.67},
                {"offset": 2, "cohorts": 1, "customers": 100, "active_pct": 2.0, "returned_by_pct": 5.0},
            ],
        )

    def test_totals(self):
        self.assertEqual(
            build()["totals"],
            {"customers": 154, "returned_in_a_later_month": 6, "returned_pct": 3.9, "customers_in_later_cohorts": 5},
        )

    def test_cumulative_returns_never_decrease_and_never_exceed_the_cohort(self):
        for c in build()["cohorts"]:
            counts = [m["returned_by_customers"] for m in c["months"]]
            self.assertEqual(counts, sorted(counts))
            self.assertTrue(all(n <= c["customers"] for n in counts))

    def test_no_complete_month_is_an_error(self):
        with self.assertRaises(AnalyticsUnavailable):
            cohorts.build_cohorts(ACTIVITY, RETURNS, [month("2017-01", False)])

    def test_no_orders_is_an_error(self):
        with self.assertRaises(AnalyticsUnavailable):
            cohorts.build_cohorts([], [], MONTHS)

    def test_definitions_and_notes_are_present_and_name_no_internals(self):
        result = build()
        self.assertTrue(all(result["definitions"].values()) and len(result["notes"]) == 4)
        text = json.dumps(result)
        for forbidden in ("marts", "staging", "orders_enriched", ".joblib", "/home/", "outputs/", "models/"):
            self.assertNotIn(forbidden, text, forbidden)

    def test_month_arithmetic_crosses_a_year_boundary(self):
        self.assertEqual(cohorts.month_index("2018-01") - cohorts.month_index("2017-12"), 1)


class ViewTests(APISimpleTestCase):
    def test_endpoint_returns_the_payload(self):
        with patch("analytics.cohorts.cohort_retention", return_value={"cohorts": []}):
            response = self.client.get("/api/analytics/cohorts/")
        self.assertEqual((response.status_code, response.data), (200, {"cohorts": []}))

    def test_failures_return_503_without_details(self):
        for error in (DatabaseError("secret path"), AnalyticsUnavailable("secret path")):
            with self.subTest(error=type(error).__name__):
                with patch("analytics.cohorts.cohort_retention", side_effect=error):
                    with self.assertLogs("analytics.views", level="ERROR"):
                        response = self.client.get("/api/analytics/cohorts/")
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.data["code"], "service_unavailable")
                self.assertNotIn("secret", str(response.data))
