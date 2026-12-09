from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase
from rest_framework.settings import api_settings
from rest_framework.test import APISimpleTestCase
from rest_framework.throttling import AnonRateThrottle


class ThrottleTests(APISimpleTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def test_anonymous_clients_are_rate_limited(self):
        with patch.dict(AnonRateThrottle.THROTTLE_RATES, {"anon": "2/min"}), \
             patch("clv.services.clv_summary", return_value={"tiers": []}):
            statuses = [self.client.get("/api/clv/summary/").status_code for _ in range(3)]
            blocked = self.client.get("/api/clv/summary/")
        self.assertEqual(statuses, [200, 200, 429])
        self.assertEqual(blocked.data["code"], "throttled")  # the common error format
        self.assertIn("Retry-After", blocked)


class AuthenticationTests(SimpleTestCase):
    def test_no_session_or_basic_authentication_classes(self):
        self.assertEqual(list(api_settings.DEFAULT_AUTHENTICATION_CLASSES), [])


class AdminRouteTests(SimpleTestCase):
    def test_admin_site_is_not_exposed(self):
        for path in ("/admin/", "/admin/login/"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)
