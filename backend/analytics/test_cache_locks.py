import threading
from unittest.mock import patch

from django.test import SimpleTestCase

from analytics import cohorts
from analytics import services as analytics_services

RAW_MONTHS = [
    {"month": "2017-01-01", "orders": 600, "delivered_orders": 550, "delivered_revenue": 1.0},
    {"month": "2017-02-01", "orders": 700, "delivered_orders": 650, "delivered_revenue": 1.0},
]
ACTIVITY = [
    {"cohort": "2017-01-01", "k": 0, "customers": 100},
    {"cohort": "2017-01-01", "k": 1, "customers": 3},
]
RETURNS = [{"cohort": "2017-01-01", "first_return": 1, "customers": 3}]


def run_with_timeout(function, seconds=5):
    """Run a function in a thread. Returns (still_running, outcome). A deadlock shows up as still_running."""
    outcome = {}

    def target():
        try:
            outcome["value"] = function()
        except BaseException as exc:  # reported by the caller
            outcome["error"] = exc

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    thread.join(seconds)
    return thread.is_alive(), outcome


class NestedCacheTests(SimpleTestCase):
    def test_cohort_retention_does_not_wait_on_its_own_cache_lock(self):
        fresh_lock = type(analytics_services._lock)()  # same kind of lock as the real one, but private to this test
        with patch.dict("analytics.services._cache", {}, clear=True), \
             patch("analytics.services._lock", fresh_lock), \
             patch("analytics.services._fetch", side_effect=lambda sql: [dict(row) for row in RAW_MONTHS]), \
             patch("analytics.cohorts._fetch",
                   side_effect=lambda sql: ACTIVITY if sql == cohorts.ACTIVITY_SQL else RETURNS):
            stuck, outcome = run_with_timeout(cohorts.cohort_retention)
        self.assertFalse(stuck, "cohort_retention is stuck: one cache build asked for a second while holding the lock")
        self.assertNotIn("error", outcome, str(outcome.get("error")))
        self.assertEqual(outcome["value"]["last_complete_month"], "2017-02")
