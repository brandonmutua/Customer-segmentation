from unittest.mock import patch

import pandas as pd
from django.test import SimpleTestCase

from analytics.test_cache_locks import run_with_timeout
from predictions import scoring
from predictions import services as prediction_services


class ScoringReferenceTests(SimpleTestCase):
    def test_reference_distribution_does_not_wait_on_its_own_cache_lock(self):
        frame = pd.DataFrame(
            {
                "customer_unique_id": ["a", "b", "c"],
                "logistic_score": [0.3, 0.1, 0.2],
                "lightgbm_score": [0.1, 0.3, 0.2],
            }
        )
        fresh_lock = type(prediction_services._lock)()
        with patch.dict("predictions.services._cache", {}, clear=True), \
             patch("predictions.services._lock", fresh_lock), \
             patch("predictions.services.resolve_snapshot", return_value="2018-03-01"), \
             patch("predictions.services._build_scored_snapshot", return_value=frame):
            stuck, outcome = run_with_timeout(scoring.reference_distribution)
        self.assertFalse(stuck, "reference_distribution is stuck: one cache build asked for a second while holding the lock")
        self.assertNotIn("error", outcome, str(outcome.get("error")))
        snapshot, distribution = outcome["value"]
        self.assertEqual(snapshot, "2018-03-01")
        self.assertEqual(list(distribution["logistic"]), [0.1, 0.2, 0.3])
        self.assertEqual(list(distribution["lightgbm"]), [0.1, 0.2, 0.3])
