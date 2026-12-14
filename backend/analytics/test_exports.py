import csv
import io
import json
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import patch

import numpy as np
from django.core.cache import cache
from django.db import DatabaseError
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APISimpleTestCase
from rest_framework.throttling import AnonRateThrottle

from analytics import exports
from clv import services as clv_services
from predictions.services import SnapshotNotFound

ID = "a" * 32
EXPECTED_KEYS = [
    "customers", "rfm-segments", "kmeans-clusters", "repeat-purchase",
    "repeat-purchase-challenger", "repeat-purchase-compare", "clv",
]
MONEY_SOURCES = {
    "monetary", "avg_order_value", "avg_freight", "clv_6m", "clv_12m",
    "expected_order_value", "first_order_value", "historical_revenue",
}


def parse(body):
    return list(csv.reader(io.StringIO(body)))


def paged(rows, total=None, calls=None):
    def fetch(offset, limit):
        if calls is not None:
            calls.append((offset, limit))
        return (len(rows) if total is None else total), rows[offset : offset + limit]

    return fetch


TEST_SPEC = exports.ExportSpec(
    key="test", title="Test", description="Test", notes=(), prepare=lambda params: None,
    columns=(
        exports.Column("id", "id", "d"),
        exports.Column("value", "value", "d"),
        exports.Column("snapshot", "snapshot", "d"),
    ),
)


def render(rows, extras=None, **fetch_kwargs):
    prepared = exports.Prepared("t.csv", paged(rows, **fetch_kwargs), extras or {"snapshot": date(2018, 9, 1)})
    return exports.render_csv(TEST_SPEC, prepared)


def run(key, params):
    spec = exports.EXPORTS[key]
    prepared = spec.prepare(params)
    body, count = exports.render_csv(spec, prepared)
    parsed = parse(body)
    return prepared, count, parsed[0], [dict(zip(parsed[0], row)) for row in parsed[1:]]


class SafeCellTests(SimpleTestCase):
    def test_formula_like_text_gets_an_apostrophe(self):
        for text in ("=SUM(A1)", "+1", "-1+2", "@cmd", "\tcell", "\rcell"):
            with self.subTest(text=text):
                self.assertEqual(exports.safe_cell(text), "'" + text)

    def test_ordinary_text_is_unchanged(self):
        for text in ("Champions", "Low-value or inactive", "0123abc", ""):
            with self.subTest(text=text):
                self.assertEqual(exports.safe_cell(text), text)

    def test_numbers_stay_numbers_even_when_negative(self):
        self.assertEqual(exports.safe_cell(-5), -5)
        self.assertEqual(exports.safe_cell(-0.5), -0.5)
        self.assertEqual(exports.safe_cell(0), 0)

    def test_missing_values_are_empty_never_zero(self):
        self.assertEqual(exports.safe_cell(None), "")
        self.assertEqual(exports.safe_cell(float("nan")), "")
        self.assertEqual(exports.safe_cell(np.float64("nan")), "")

    def test_other_types(self):
        self.assertEqual(exports.safe_cell(True), "true")
        self.assertEqual(exports.safe_cell(False), "false")
        self.assertEqual(exports.safe_cell(np.bool_(True)), "true")
        self.assertEqual(exports.safe_cell(Decimal("141.90")), "141.90")
        self.assertEqual(exports.safe_cell(date(2018, 9, 1)), "2018-09-01")
        self.assertEqual(exports.safe_cell(datetime(2018, 9, 1, 12, 30)), "2018-09-01T12:30:00")
        self.assertEqual(exports.safe_cell(np.int64(3)), 3)


class RenderTests(SimpleTestCase):
    def test_header_rows_and_constant_columns(self):
        body, count = render([{"id": "a", "value": 1}, {"id": "b", "value": None}])
        self.assertEqual(count, 2)
        self.assertEqual(
            parse(body),
            [["id", "value", "snapshot"], ["a", "1", "2018-09-01"], ["b", "", "2018-09-01"]],
        )

    def test_lines_end_with_crlf(self):
        body, _ = render([{"id": "a", "value": 1}])
        self.assertEqual(body, "id,value,snapshot\r\na,1,2018-09-01\r\n")

    def test_pages_are_read_in_order_and_written_once(self):
        rows = [{"id": name, "value": index} for index, name in enumerate("abcde")]
        calls = []
        with patch("analytics.exports.PAGE_SIZE", 2):
            body, count = render(rows, calls=calls)
        self.assertEqual(count, 5)
        self.assertEqual(calls, [(0, 2), (2, 2), (4, 2)])
        self.assertEqual([r[0] for r in parse(body)[1:]], list("abcde"))

    def test_no_extra_page_when_the_rows_fill_the_pages_exactly(self):
        calls = []
        with patch("analytics.exports.PAGE_SIZE", 2):
            render([{"id": name, "value": 1} for name in "abcd"], calls=calls)
        self.assertEqual(calls, [(0, 2), (2, 2)])

    def test_no_rows_gives_a_header_only(self):
        body, count = render([])
        self.assertEqual((count, body), (0, "id,value,snapshot\r\n"))

    @override_settings(EXPORT_MAX_ROWS=3)
    def test_a_file_above_the_cap_is_refused_and_one_at_the_cap_is_not(self):
        with self.assertRaises(exports.ExportTooLarge) as caught:
            render([{"id": name, "value": 1} for name in "abcd"])
        self.assertEqual((caught.exception.rows, caught.exception.limit), (4, 3))
        _, count = render([{"id": name, "value": 1} for name in "abc"])
        self.assertEqual(count, 3)

    def test_an_incomplete_file_is_never_returned(self):
        with patch("analytics.exports.PAGE_SIZE", 2):
            with self.assertRaises(exports.ExportIncomplete):
                render([{"id": "a", "value": 1}, {"id": "b", "value": 2}], total=5)

    def test_a_missing_key_is_an_error_not_a_blank_column(self):
        with self.assertRaises(KeyError):
            render([{"id": "a"}])

    def test_formula_text_is_escaped_in_the_file(self):
        body, _ = render([{"id": "=HYPERLINK(1)", "value": -3}])
        self.assertEqual(parse(body)[1][:2], ["'=HYPERLINK(1)", "-3"])


class RegistryTests(SimpleTestCase):
    def test_the_expected_exports_exist(self):
        self.assertEqual(list(exports.EXPORTS), EXPECTED_KEYS)

    def test_headers_are_unique_and_everything_is_described(self):
        for spec in exports.EXPORTS.values():
            headers = [c.header for c in spec.columns]
            with self.subTest(export=spec.key):
                self.assertEqual(len(headers), len(set(headers)))
                self.assertTrue(spec.title and spec.description and spec.notes)
                self.assertTrue(all(c.description for c in spec.columns))

    def test_money_columns_say_their_currency(self):
        for spec in exports.EXPORTS.values():
            suffix = "_gbp" if spec.key == "clv" else "_brl"
            for column in spec.columns:
                if column.key in MONEY_SOURCES:
                    with self.subTest(export=spec.key, column=column.header):
                        self.assertTrue(column.header.endswith(suffix))

    def test_the_undocumented_late_delivery_rate_is_not_exported(self):
        for spec in exports.EXPORTS.values():
            self.assertNotIn("late_delivery_rate", [c.key for c in spec.columns])

    def test_the_clv_currency_label_still_says_gbp(self):
        # The CLV columns are named *_gbp; this fails if the API's own currency text ever changes.
        self.assertTrue(clv_services.clv_metadata()["currency"].startswith("GBP"))


class ExportContentTests(SimpleTestCase):
    def test_customers(self):
        row = {
            "customer_unique_id": ID, "first_order_date": date(2018, 5, 1), "last_order_date": date(2018, 5, 10),
            "frequency": 2, "monetary": Decimal("141.90"), "avg_order_value": Decimal("70.95"),
            "avg_review_score": None, "late_delivery_rate": Decimal("0.00"), "recency_days": 161,
        }
        with patch("customers.services.list_customers", return_value=(1, [row])) as service:
            prepared, count, header, rows = run("customers", {"ordering": "-monetary", "min_orders": 2})
        self.assertEqual(prepared.filename, "olist-customers.csv")
        self.assertEqual(count, 1)
        self.assertNotIn("late_delivery_rate", header)
        self.assertEqual(
            rows[0],
            {
                "customer_unique_id": ID, "first_order_date": "2018-05-01", "last_order_date": "2018-05-10",
                "order_count": "2", "total_spent_brl": "141.90", "avg_order_value_brl": "70.95",
                "avg_review_score": "", "days_since_last_order": "161",
            },
        )
        self.assertEqual(service.call_args.kwargs, {"limit": 5000, "offset": 0, "ordering": "-monetary", "min_orders": 2})

    def test_rfm(self):
        row = {
            "customer_unique_id": ID, "recency_days": 136.0, "frequency": 2.0, "monetary": 214.9,
            "r_score": 4, "f_score": 3, "m_score": 5, "segment": "Champions",
        }
        with patch("segmentation.services.list_rfm_customers", return_value=(1, [row])) as service, \
             patch("segmentation.services.rfm_metadata", return_value={"snapshot_date": date(2018, 9, 1)}):
            prepared, _, _, rows = run("rfm-segments", {"ordering": "-monetary", "segment": "Lapsed high-value"})
            plain, _, _, _ = run("rfm-segments", {"ordering": "customer_unique_id"})
        self.assertEqual(prepared.filename, "olist-rfm-lapsed-high-value.csv")
        self.assertEqual(plain.filename, "olist-rfm-all-segments.csv")
        self.assertEqual(rows[0]["snapshot_date"], "2018-09-01")
        self.assertEqual((rows[0]["purchase_days"], rows[0]["total_spent_brl"]), ("2.0", "214.9"))
        self.assertEqual(service.call_args_list[0].kwargs["segment"], "Lapsed high-value")

    def test_kmeans_keeps_original_missing_values_empty(self):
        row = {
            "customer_unique_id": ID, "cluster": 1, "kmeans_segment": "Older, low spend", "recency_days": 380.0,
            "frequency": 1.0, "monetary": 105.0, "avg_review_score": None, "avg_delivery_days": 12.0,
            "avg_freight": 17.0, "has_imputed_inputs": True,
        }
        with patch("segmentation.kmeans_service.list_kmeans_customers", return_value=(1, [row])), \
             patch("segmentation.kmeans_service.kmeans_metadata", return_value={"snapshot_date": date(2018, 9, 1)}):
            prepared, _, _, rows = run("kmeans-clusters", {"segment": "Older, low spend"})
        self.assertEqual(prepared.filename, "olist-kmeans-older-low-spend.csv")
        self.assertEqual((rows[0]["avg_review_score"], rows[0]["input_filled_in"]), ("", "true"))
        self.assertEqual(rows[0]["segment"], "Older, low spend")

    def test_score_exports_map_the_sort_order_and_carry_the_in_sample_flag(self):
        row = {
            "customer_unique_id": ID, "logistic_score": 0.05, "logistic_percentile": 99.0,
            "lightgbm_score": 0.04, "lightgbm_percentile": 98.0,
        }
        cases = [
            ("repeat-purchase", "-score", "logistic_score", True, "repeat-purchase-logistic-regression-2018-03-01.csv"),
            ("repeat-purchase-challenger", "score", "lightgbm_score", False, "repeat-purchase-lightgbm-2018-03-01.csv"),
            ("repeat-purchase-compare", "-lightgbm_score", "lightgbm_score", True, "repeat-purchase-compare-2018-03-01.csv"),
        ]
        for key, ordering, column, descending, filename in cases:
            with self.subTest(export=key):
                with patch("predictions.services.resolve_snapshot", return_value="2018-03-01"), \
                     patch("predictions.services.prediction_metadata", return_value={"snapshot_in_training_data": True}), \
                     patch("predictions.services.list_predictions", return_value=(1, [row])) as service:
                    prepared, _, _, rows = run(key, {"ordering": ordering, "customer_id": ID})
                self.assertEqual(prepared.filename, filename)
                self.assertEqual(service.call_args.kwargs["sort_column"], column)
                self.assertEqual(service.call_args.kwargs["descending"], descending)
                self.assertEqual(service.call_args.kwargs["customer_id"], ID)
                self.assertEqual(rows[0]["snapshot_in_training_data"], "true")
                self.assertEqual(rows[0]["snapshot_date"], "2018-03-01")

    def test_single_model_files_name_their_model(self):
        row = {"customer_unique_id": ID, "logistic_score": 0.05, "logistic_percentile": 99.0}
        with patch("predictions.services.resolve_snapshot", return_value="2018-03-01"), \
             patch("predictions.services.prediction_metadata", return_value={"snapshot_in_training_data": False}), \
             patch("predictions.services.list_predictions", return_value=(1, [row])):
            _, _, _, rows = run("repeat-purchase", {"ordering": "-score"})
        self.assertEqual(rows[0]["model"], "Logistic Regression (reference model)")
        self.assertEqual((rows[0]["score"], rows[0]["percentile"]), ("0.05", "99.0"))
        self.assertEqual(rows[0]["snapshot_in_training_data"], "false")

    def test_clv_from_patched_rows(self):
        row = {
            "customer_id": 12347, "tier": "Top 10%", "clv_6m": 1732.62, "clv_12m": 3349.36,
            "expected_order_value": 615.71, "spend_basis": "own_repeat_average", "p_alive": 0.9895,
            "repeat_purchase_days": 7, "days_since_last_purchase": 2, "customer_age_days": 404,
            "first_order_value": 611.53, "historical_revenue": 4921.53,
        }
        with patch("clv.services.list_clv", return_value=(1, [row])) as service:
            prepared, _, header, rows = run("clv", {"ordering": "-clv_12m", "tier": "Top 10%"})
        self.assertEqual(prepared.filename, "clv-online-retail-ii-gbp-top-10.csv")
        self.assertEqual(rows[0]["clv_12m_gbp"], "3349.36")
        self.assertEqual(service.call_args.kwargs["sort_column"], "clv_12m")
        self.assertTrue(service.call_args.kwargs["descending"])
        self.assertEqual(header[0], "customer_id")


class RealClvExportTests(SimpleTestCase):
    """Reads the real CLV files (no database needed)."""

    def test_full_export(self):
        spec = exports.EXPORTS["clv"]
        body, count = exports.render_csv(spec, spec.prepare({"ordering": "-clv_12m"}))
        parsed = parse(body)
        self.assertEqual((count, len(parsed)), (5838, 5839))
        self.assertEqual(parsed[0], [c.header for c in spec.columns])
        top = dict(zip(parsed[0], parsed[1]))
        self.assertAlmostEqual(float(top["clv_12m_gbp"]), 245340.38, places=2)

    def test_top_tier_and_one_customer(self):
        spec = exports.EXPORTS["clv"]
        _, tier_count = exports.render_csv(spec, spec.prepare({"ordering": "-clv_12m", "tier": "Top 10%"}))
        self.assertEqual(tier_count, 584)
        body, count = exports.render_csv(spec, spec.prepare({"ordering": "-clv_12m", "customer_id": 12347}))
        self.assertEqual(count, 1)
        row = dict(zip(*parse(body)))
        self.assertEqual((row["tier"], row["repeat_purchase_days"], row["spend_basis"]), ("Top 10%", "7", "own_repeat_average"))
        self.assertAlmostEqual(float(row["clv_12m_gbp"]), 3349.36, places=2)


class ExportViewTests(APISimpleTestCase):
    base = "/api/analytics/exports/"

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    CUSTOMER_ROW = {
        "customer_unique_id": ID, "first_order_date": date(2018, 5, 1), "last_order_date": date(2018, 5, 10),
        "frequency": 2, "monetary": Decimal("141.90"), "avg_order_value": Decimal("70.95"),
        "avg_review_score": Decimal("5.00"), "late_delivery_rate": Decimal("0.00"), "recency_days": 161,
    }

    def test_index_lists_every_export_with_filters_and_columns(self):
        response = self.client.get(self.base)
        self.assertEqual(response.status_code, 200)
        items = response.data["exports"]
        self.assertEqual([item["key"] for item in items], EXPECTED_KEYS)
        for item in items:
            spec = exports.EXPORTS[item["key"]]
            self.assertEqual([c["name"] for c in item["columns"]], [c.header for c in spec.columns])
            self.assertTrue(item["path"].endswith(f"{item['key']}.csv") and item["notes"])
        customers = next(item for item in items if item["key"] == "customers")
        self.assertEqual({f["name"] for f in customers["filters"]}, {"min_orders", "max_recency_days", "ordering"})
        ordering = next(f for f in customers["filters"] if f["name"] == "ordering")
        self.assertIn("-monetary", ordering["allowed"])
        self.assertNotIn("late_delivery_rate", ordering["allowed"])
        self.assertEqual(response.data["max_rows"], exports.max_rows())

    def test_index_exposes_no_internal_names(self):
        text = json.dumps(self.client.get(self.base).data)
        for forbidden in ("marts", "staging", "customer_rfm", "segmentation_features", "pit_features",
                          "orders_enriched", ".joblib", ".pkl", "/home/", "outputs/", "models/"):
            self.assertNotIn(forbidden, text, forbidden)

    def test_download(self):
        with patch("customers.services.list_customers", return_value=(1, [self.CUSTOMER_ROW])):
            response = self.client.get(self.base + "customers.csv?min_orders=2")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertEqual(response["Content-Disposition"], 'attachment; filename="olist-customers.csv"')
        self.assertEqual(response["X-Export-Row-Count"], "1")
        parsed = parse(response.content.decode())
        self.assertEqual(parsed[0][:5], ["customer_unique_id", "first_order_date", "last_order_date", "order_count", "total_spent_brl"])
        self.assertEqual(parsed[1][4], "141.90")

    def test_accept_header_does_not_cause_a_406(self):
        with patch("customers.services.list_customers", return_value=(0, [])):
            for accept in ("text/csv", "application/json", "text/html"):
                with self.subTest(accept=accept):
                    self.assertEqual(self.client.get(self.base + "customers.csv", HTTP_ACCEPT=accept).status_code, 200)

    def test_formula_text_is_escaped_through_the_endpoint(self):
        row = {**self.CUSTOMER_ROW, "customer_unique_id": "=cmd|' /C calc'!A0"}
        with patch("customers.services.list_customers", return_value=(1, [row])):
            body = self.client.get(self.base + "customers.csv").content.decode()
        self.assertIn("'=cmd", body)

    def test_unknown_export_is_a_json_404(self):
        response = self.client.get(self.base + "nothing.csv")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["code"], "not_found")

    def test_invalid_filters_return_400(self):
        for url in ("customers.csv?ordering=late_delivery_rate", "customers.csv?min_orders=0",
                    "customers.csv?max_recency_days=-1", "rfm-segments.csv?segment=Nonsense",
                    "kmeans-clusters.csv?segment=Nonsense", "clv.csv?tier=Nonsense", "clv.csv?customer_id=abc",
                    "repeat-purchase.csv?snapshot=yesterday", "repeat-purchase.csv?customer_id=zz",
                    "repeat-purchase.csv?ordering=logistic_score", "repeat-purchase-compare.csv?ordering=score"):
            with self.subTest(url=url):
                response = self.client.get(self.base + url)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.data["code"], "validation_error")

    @override_settings(EXPORT_MAX_ROWS=1)
    def test_too_large_is_refused_with_a_clear_error(self):
        with patch("customers.services.list_customers", return_value=(5, [self.CUSTOMER_ROW])):
            response = self.client.get(self.base + "customers.csv")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "export_too_large")
        self.assertIn("5 rows", response.data["detail"])

    def test_unknown_snapshot_keeps_its_list_of_dates(self):
        with patch("predictions.services.resolve_snapshot", side_effect=SnapshotNotFound(["2018-03-01"])):
            response = self.client.get(self.base + "repeat-purchase.csv?snapshot=2018-09-01")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "unknown_snapshot")
        self.assertEqual(response.data["available_snapshots"], ["2018-03-01"])

    def test_failures_return_503_without_details(self):
        with patch("customers.services.list_customers", side_effect=DatabaseError("secret path")):
            with self.assertLogs("analytics.export_views", level="ERROR"):
                response = self.client.get(self.base + "customers.csv")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data["code"], "service_unavailable")
        self.assertNotIn("secret", str(response.data))

    def test_only_get_is_allowed(self):
        self.assertEqual(self.client.post(self.base + "customers.csv").status_code, 405)

    def test_downloads_have_their_own_stricter_limit(self):
        with patch.dict(AnonRateThrottle.THROTTLE_RATES, {"exports": "2/min"}), \
             patch("customers.services.list_customers", return_value=(0, [])):
            codes = [self.client.get(self.base + "customers.csv").status_code for _ in range(3)]
            index = self.client.get(self.base).status_code
        self.assertEqual(codes, [200, 200, 429])
        self.assertEqual(index, 200)  # the index is not a download
