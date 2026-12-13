from datetime import date
from unittest.mock import patch

import pandas as pd
from django.test import SimpleTestCase
from rest_framework.test import APISimpleTestCase

from segmentation import services

FRAME = pd.DataFrame(
    {
        "customer_unique_id": ["a", "b", "c", "d"],
        "snapshot_date": [date(2018, 9, 1)] * 4,
        "recency_days": [10.0, 300.0, 50.0, 50.0],
        "frequency": [1.0, 2.0, 3.0, 1.0],
        "monetary": [100.0, 500.0, 500.0, 20.0],
        "r_score": [5, 1, 4, 4],
        "f_score": [1, 3, 5, 1],
        "m_score": [3, 5, 5, 1],
        "segment": ["Potential loyalists", "At-risk customers", "Champions", "At-risk customers"],
    }
)


def ids(**kwargs):
    with patch("segmentation.services.get_scored_customers", return_value=FRAME):
        total, rows = services.list_rfm_customers(**{"limit": 10, "offset": 0, **kwargs})
    return total, [row["customer_unique_id"] for row in rows]


class OrderingTests(SimpleTestCase):
    def test_default_is_customer_id(self):
        self.assertEqual(ids(), (4, ["a", "b", "c", "d"]))

    def test_spend_highest_first_with_stable_ties(self):
        self.assertEqual(ids(ordering="-monetary")[1], ["b", "c", "a", "d"])  # b and c tie, so by id

    def test_spend_lowest_first(self):
        self.assertEqual(ids(ordering="monetary")[1], ["d", "a", "b", "c"])

    def test_recency_ascending_and_descending(self):
        self.assertEqual(ids(ordering="recency_days")[1], ["a", "c", "d", "b"])
        self.assertEqual(ids(ordering="-recency_days")[1], ["b", "c", "d", "a"])

    def test_purchase_days_uses_the_frequency_column(self):
        self.assertEqual(ids(ordering="-purchase_days")[1], ["c", "b", "a", "d"])

    def test_segment_filter_and_ordering_combine(self):
        self.assertEqual(ids(segment="At-risk customers", ordering="-monetary"), (2, ["b", "d"]))

    def test_pagination_follows_the_ordering(self):
        self.assertEqual(ids(ordering="-monetary", limit=2, offset=1)[1], ["c", "a"])

    def test_unknown_ordering_is_rejected(self):
        for bad in ("frequency", "r_score", "monetary; drop", ""):
            with self.subTest(ordering=bad):
                with self.assertRaises(ValueError):
                    ids(ordering=bad)


class OrderingParameterTests(APISimpleTestCase):
    def test_valid_ordering_reaches_the_service(self):
        with patch("segmentation.services.list_rfm_customers", return_value=(0, [])) as service, \
             patch("segmentation.services.rfm_metadata", return_value={"snapshot_date": "2018-09-01"}):
            response = self.client.get("/api/segmentation/rfm/?ordering=-monetary&segment=Champions")
        self.assertEqual(response.status_code, 200)
        service.assert_called_once_with(limit=50, offset=0, segment="Champions", ordering="-monetary")

    def test_default_ordering_is_customer_id(self):
        with patch("segmentation.services.list_rfm_customers", return_value=(0, [])) as service, \
             patch("segmentation.services.rfm_metadata", return_value={"snapshot_date": "2018-09-01"}):
            self.client.get("/api/segmentation/rfm/")
        self.assertEqual(service.call_args.kwargs["ordering"], "customer_unique_id")

    def test_old_and_unknown_orderings_return_400(self):
        for bad in ("frequency", "-customer_unique_id", "score", "-r_score"):
            with self.subTest(ordering=bad):
                response = self.client.get(f"/api/segmentation/rfm/?ordering={bad}")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.data["code"], "validation_error")
