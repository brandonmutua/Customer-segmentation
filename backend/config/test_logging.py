import logging

from django.conf import settings
from django.test import SimpleTestCase


class LoggingConfigTests(SimpleTestCase):
    def test_console_handler_has_a_timestamped_format(self):
        fmt = settings.LOGGING["formatters"]["standard"]["format"]
        for field in ("%(asctime)s", "%(levelname)s", "%(name)s", "%(message)s"):
            self.assertIn(field, fmt)
        self.assertIn("console", settings.LOGGING["root"]["handlers"])

    def test_django_error_email_handler_is_removed(self):
        # Django's default config attaches an AdminEmailHandler; this API sends no email.
        self.assertEqual(logging.getLogger("django").handlers, [])

    def test_app_loggers_reach_a_handler(self):
        for name in ("customers.views", "segmentation.services", "predictions.views",
                     "clv.services", "analytics.services", "config.api_errors"):
            with self.subTest(logger=name):
                self.assertTrue(logging.getLogger(name).hasHandlers())
