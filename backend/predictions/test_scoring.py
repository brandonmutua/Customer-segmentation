import json
from unittest.mock import patch

import numpy as np
import pandas as pd
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APISimpleTestCase
from rest_framework.throttling import AnonRateThrottle

from predictions import scoring, services
from src import customer_value_lightgbm_model as lgbm
from src import customer_value_logistic_regression as lr

FEATURES = scoring.ALL_FEATURES
OPTIONAL = {"mean_gap_days", "avg_review_score"}


def stats(optional):
    return {
        "min": 0.0, "max": 1000.0, "median": 5.0,
        "missing": 100 if optional else 0, "missing_share": 0.01 if optional else 0.0,
    }


REF = {"snapshot_date": "2018-03-01", "customers": 56630, "features": {n: stats(n in OPTIONAL) for n in FEATURES}}
DIST = ("2018-03-01", {"logistic": np.linspace(0.0005, 0.9, 2000), "lightgbm": np.linspace(0.005, 0.37, 2000)})
GOOD = {name: 5.0 for name in FEATURES}
FORBIDDEN = ("marts", "staging", "pit_features", ".joblib", ".pkl", "/home/", "outputs/", "models/")


class PercentileTests(SimpleTestCase):
    def test_bounds_and_ties(self):
        reference = np.array([0.1, 0.2, 0.3, 0.4])
        out = scoring.percentiles(np.array([0.0, 0.1, 0.25, 0.4, 0.5]), reference)
        self.assertEqual(list(out), [0.0, 25.0, 50.0, 100.0, 100.0])

    def test_higher_scores_never_get_lower_percentiles(self):
        values = np.sort(np.random.default_rng(1).random(50))
        out = scoring.percentiles(values, DIST[1]["logistic"])
        self.assertTrue((np.diff(out) >= 0).all())


class ScoringApiTestCase(APISimpleTestCase):
    url = "/api/predictions/score/"

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        for target, value in (("predictions.scoring.feature_reference", REF),
                              ("predictions.scoring.reference_distribution", DIST)):
            patcher = patch(target, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def post(self, body, **extra):
        return self.client.post(self.url, data=json.dumps(body), content_type="application/json", **extra)

    def one(self, features, **top):
        return self.post({"rows": [{"id": "r1", "features": features}], **top})


class SchemaTests(ScoringApiTestCase):
    def test_schema(self):
        response = self.client.get("/api/predictions/input-schema/")
        self.assertEqual(response.status_code, 200)
        data = response.data
        by_name = {f["name"]: f for f in data["features"]}
        self.assertEqual(list(by_name), FEATURES)
        self.assertEqual(len(FEATURES), 17)
        self.assertEqual(by_name["tenure_days"]["used_by"], ["lightgbm"])
        self.assertEqual(by_name["order_days"]["used_by"], ["logistic", "lightgbm"])
        self.assertTrue(by_name["order_days"]["required"])
        self.assertFalse(by_name["mean_gap_days"]["required"])
        self.assertEqual(by_name["mean_gap_days"]["missing_in_reference_pct"], 1.0)
        self.assertIsNotNone(by_name["recency_days"]["description"])
        self.assertEqual(set(data["example_row"]), set(FEATURES))
        self.assertEqual(data["limits"]["max_rows"], scoring.max_rows())
        self.assertEqual(data["reference"]["snapshot_date"], "2018-03-01")
        self.assertTrue(data["reference"]["snapshot_in_training_data"])
        self.assertEqual(data["request_format"]["method"], "POST")
        text = json.dumps(data)
        for forbidden in FORBIDDEN:
            self.assertNotIn(forbidden, text, forbidden)


class ScoringTests(ScoringApiTestCase):
    def test_both_models(self):
        response = self.one(GOOD)
        self.assertEqual(response.status_code, 200)
        data = response.data
        self.assertEqual((data["model"], data["count"], data["ignored_features"]), ("both", 1, []))
        result = data["results"][0]
        self.assertEqual((result["index"], result["id"], result["warnings"]), (0, "r1", []))
        for model in ("logistic", "lightgbm"):
            self.assertTrue(0 <= result[model]["score"] <= 1)
            self.assertTrue(0 <= result[model]["percentile"] <= 100)
        self.assertTrue(data["reference"]["snapshot_in_training_data"])
        for forbidden in FORBIDDEN:
            self.assertNotIn(forbidden, json.dumps(data), forbidden)

    def test_the_endpoint_matches_the_project_predict_functions(self):
        models = services.load_models()
        frame = pd.DataFrame([GOOD], columns=FEATURES, dtype=float)
        expected_lr = round(float(lr.predict_repeat_purchase(frame, model=models["logistic"])[0]), 6)
        expected_lgb = round(float(lgbm.predict_repeat_purchase(frame, model=models["lightgbm"])[0]), 6)
        result = self.one(GOOD).data["results"][0]
        self.assertEqual(result["logistic"]["score"], expected_lr)
        self.assertEqual(result["lightgbm"]["score"], expected_lgb)

    def test_logistic_only_ignores_features_it_does_not_use(self):
        data = self.one(GOOD, model="logistic").data
        self.assertNotIn("lightgbm", data["results"][0])
        self.assertEqual(data["ignored_features"], sorted(set(FEATURES) - set(lr.LOGISTIC_FEATURES)))
        self.assertEqual(data["models"], [scoring.MODEL_LABELS["logistic"]])

    def test_lightgbm_only(self):
        data = self.one(GOOD, model="lightgbm").data
        self.assertNotIn("logistic", data["results"][0])
        self.assertEqual(data["ignored_features"], [])

    def test_logistic_only_does_not_need_the_features_only_lightgbm_uses(self):
        only = {name: 5.0 for name in lr.LOGISTIC_FEATURES}
        self.assertEqual(self.one(only, model="logistic").status_code, 200)
        self.assertEqual(self.one(only, model="both").status_code, 400)  # tenure_days etc. are required for both

    def test_an_optional_feature_may_be_null_or_left_out_and_gives_the_same_result(self):
        omitted = {k: v for k, v in GOOD.items() if k != "mean_gap_days"}
        explicit_null = {**GOOD, "mean_gap_days": None}
        a = self.one(omitted).data["results"][0]
        b = self.one(explicit_null).data["results"][0]
        self.assertEqual((a["logistic"], a["lightgbm"]), (b["logistic"], b["lightgbm"]))

    def test_a_row_scores_the_same_alone_and_in_a_batch(self):
        other = {**GOOD, "monetary": 900.0, "order_days": 8.0}
        alone = self.post({"rows": [{"features": GOOD}]}).data["results"][0]
        batch = self.post({"rows": [{"features": other}, {"features": GOOD}]}).data["results"][1]
        for model in ("logistic", "lightgbm"):
            self.assertEqual(alone[model], batch[model])

    def test_values_outside_the_observed_range_are_scored_with_a_warning(self):
        result = self.one({**GOOD, "monetary": 5000.0}).data["results"][0]
        self.assertEqual(len(result["warnings"]), 1)
        self.assertIn("monetary", result["warnings"][0])
        self.assertIn("above the highest value", result["warnings"][0])
        self.assertIn("logistic", result)

    def test_integer_ids_and_missing_ids(self):
        data = self.post({"rows": [{"id": 7, "features": GOOD}, {"features": GOOD}]}).data
        self.assertEqual([r["id"] for r in data["results"]], ["7", None])


class RejectionTests(ScoringApiTestCase):
    def problems(self, features, **top):
        response = self.one(features, **top)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "invalid_rows")
        return response.data["errors"]["rows"][0]["problems"]

    def test_a_missing_required_feature(self):
        problems = self.problems({k: v for k, v in GOOD.items() if k != "order_days"})
        self.assertEqual(problems, ["order_days is required"])

    def test_negative_values_are_rejected_not_scored(self):
        self.assertEqual(self.problems({**GOOD, "order_days": -1}), ["order_days must not be negative"])

    def test_non_numbers_are_rejected(self):
        for bad in (True, "5", [1], {"a": 1}):
            with self.subTest(value=bad):
                self.assertEqual(self.problems({**GOOD, "monetary": bad}), ["monetary must be a number"])

    def test_unknown_features_are_rejected(self):
        self.assertEqual(self.problems({**GOOD, "colour": 3}), ["unknown feature 'colour'"])

    def test_infinite_numbers_are_rejected(self):
        raw = json.dumps({"rows": [{"features": GOOD}]}).replace("5.0", "1e999", 1)
        response = self.client.post(self.url, data=raw, content_type="application/json")
        self.assertEqual(response.status_code, 400)

    def test_all_problems_in_a_row_are_reported_and_nothing_is_scored(self):
        features = {k: v for k, v in GOOD.items() if k != "order_days"}
        features.update({"monetary": -2, "colour": 1})
        response = self.one(features)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(response.data["errors"]["rows"][0]["problems"]), 3)
        self.assertNotIn("results", response.data)

    def test_one_bad_row_rejects_the_whole_request(self):
        response = self.post({"rows": [{"features": GOOD}, {"id": "bad", "features": {**GOOD, "monetary": -1}}]})
        self.assertEqual(response.status_code, 400)
        errors = response.data["errors"]
        self.assertEqual((errors["invalid_rows"], errors["rows"][0]["row"], errors["rows"][0]["id"]), (1, 1, "bad"))

    def test_the_number_of_reported_rows_is_capped(self):
        rows = [{"features": {**GOOD, "monetary": -1}} for _ in range(scoring.MAX_REPORTED_ROW_ERRORS + 5)]
        errors = self.post({"rows": rows}).data["errors"]
        self.assertEqual((errors["invalid_rows"], errors["shown"]), (len(rows), scoring.MAX_REPORTED_ROW_ERRORS))

    def test_bad_ids(self):
        for bad in ("x" * (scoring.MAX_ID_LENGTH + 1), 1.5, True, ["a"]):
            with self.subTest(id=bad):
                response = self.post({"rows": [{"id": bad, "features": GOOD}]})
                self.assertEqual(response.status_code, 400)

    def test_bad_structure(self):
        cases = [[1, 2], {"rows": []}, {"rows": "x"}, {}, {"rows": [1]}, {"rows": [{"features": "x"}]},
                 {"rows": [{"features": GOOD, "extra": 1}]}, {"rows": [{"features": GOOD}], "colour": 1},
                 {"rows": [{"features": GOOD}], "model": "svm"}]
        for body in cases:
            with self.subTest(body=body):
                response = self.post(body)
                self.assertEqual(response.status_code, 400)
                self.assertIn(response.data["code"], {"validation_error", "invalid_rows"})

    @override_settings(SCORE_MAX_ROWS=2)
    def test_too_many_rows(self):
        response = self.post({"rows": [{"features": GOOD}] * 3})
        self.assertEqual((response.status_code, response.data["code"]), (400, "too_many_rows"))
        self.assertEqual(response.data["errors"], {"max_rows": 2})

    @override_settings(SCORE_MAX_BODY_BYTES=10)
    def test_oversized_bodies_are_refused_before_parsing(self):
        response = self.one(GOOD)
        self.assertEqual((response.status_code, response.data["code"]), (413, "payload_too_large"))

    def test_only_json_is_accepted(self):
        response = self.client.post(self.url, data={"rows": "x"})
        self.assertEqual((response.status_code, response.data["code"]), (415, "unsupported_media_type"))

    def test_get_is_not_allowed(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_malformed_json_is_a_400(self):
        response = self.client.post(self.url, data="{not json", content_type="application/json")
        self.assertEqual((response.status_code, response.data["code"]), (400, "bad_request"))


class ReliabilityTests(ScoringApiTestCase):
    def test_a_scoring_failure_is_a_503_without_details(self):
        with patch("predictions.scoring.score", side_effect=services.PredictionsUnavailable("secret path")):
            with self.assertLogs("predictions.scoring_views", level="ERROR"):
                response = self.one(GOOD)
        self.assertEqual((response.status_code, response.data["code"]), (503, "service_unavailable"))
        self.assertNotIn("secret", str(response.data))

    def test_invalid_model_output_is_refused(self):
        with patch("predictions.scoring.lr.predict_repeat_purchase", return_value=np.array([float("nan")])):
            with self.assertLogs("predictions.scoring_views", level="ERROR"):
                response = self.one(GOOD)
        self.assertEqual(response.status_code, 503)

    def test_scoring_has_its_own_stricter_limit(self):
        with patch.dict(AnonRateThrottle.THROTTLE_RATES, {"scoring": "2/min"}):
            codes = [self.one(GOOD).status_code for _ in range(3)]
            schema = self.client.get("/api/predictions/input-schema/").status_code
        self.assertEqual(codes, [200, 200, 429])
        self.assertEqual(schema, 200)
