import json

from django.conf import settings
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APISimpleTestCase

from config import system


class ParseRateTests(SimpleTestCase):
    def test_common_formats(self):
        self.assertEqual(system.parse_rate("120/min"), {"rate": "120/min", "requests": 120, "per": "minute"})
        self.assertEqual(system.parse_rate("10/hour"), {"rate": "10/hour", "requests": 10, "per": "hour"})
        self.assertEqual(system.parse_rate("5/s"), {"rate": "5/s", "requests": 5, "per": "second"})
        self.assertEqual(system.parse_rate("2/day"), {"rate": "2/day", "requests": 2, "per": "day"})

    def test_unreadable_values_keep_only_the_raw_text(self):
        for bad in ("many", "x/min", "10/year", "10/", "/min"):
            with self.subTest(rate=bad):
                self.assertEqual(system.parse_rate(bad), {"rate": bad})

    def test_a_missing_value_is_none(self):
        self.assertIsNone(system.parse_rate(None))
        self.assertIsNone(system.parse_rate(30))


class DescribeSystemTests(SimpleTestCase):
    def test_limits_follow_the_settings(self):
        rest = {
            **settings.REST_FRAMEWORK,
            "DEFAULT_THROTTLE_RATES": {"anon": "120/min", "exports": "10/min", "scoring": "30/min"},
        }
        with override_settings(REST_FRAMEWORK=rest, EXPORT_MAX_ROWS=5, SCORE_MAX_ROWS=7, SCORE_MAX_BODY_BYTES=900):
            limits = system.describe_system()["limits"]
        self.assertEqual(limits["requests"], {"rate": "120/min", "requests": 120, "per": "minute"})
        self.assertEqual(limits["downloads"]["requests"], 10)
        self.assertEqual(limits["scoring"]["requests"], 30)
        self.assertEqual((limits["export_max_rows"], limits["score_max_rows"], limits["score_max_body_bytes"]), (5, 7, 900))

    def test_a_limit_that_is_not_configured_is_none(self):
        rest = {**settings.REST_FRAMEWORK, "DEFAULT_THROTTLE_RATES": {"anon": "120/min"}}
        with override_settings(REST_FRAMEWORK=rest):
            limits = system.describe_system()["limits"]
        self.assertIsNone(limits["scoring"])
        self.assertIsNone(limits["downloads"])

    def test_access_facts(self):
        access = system.describe_system()["access"]
        self.assertEqual(access["authentication"], "none")
        self.assertIs(access["stores_data"], False)
        self.assertEqual([w["path"] for w in access["writes"]], ["/api/predictions/score/"])

    def test_nothing_sensitive_is_returned(self):
        text = json.dumps(system.describe_system())
        sensitive = [
            settings.SECRET_KEY,
            settings.DATABASES["default"]["PASSWORD"],
            settings.DATABASES["warehouse"]["PASSWORD"],
            settings.DATABASES["default"]["NAME"],
            settings.DATABASES["default"]["USER"],
            settings.DATABASES["warehouse"]["USER"],
        ]
        for value in sensitive:
            if isinstance(value, str) and len(value) >= 6:
                self.assertNotIn(value, text)
        for fragment in ("localhost", "127.0.0.1", "/home/", ".env", "marts", "staging", ".joblib"):
            self.assertNotIn(fragment, text, fragment)


class ViewTests(APISimpleTestCase):
    def test_endpoint(self):
        response = self.client.get("/api/system/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.data), {"access", "limits", "notes"})
        self.assertEqual(response.data["access"]["authentication"], "none")

    def test_only_get_is_allowed(self):
        response = self.client.post("/api/system/")
        self.assertEqual((response.status_code, response.data["code"]), (405, "method_not_allowed"))
