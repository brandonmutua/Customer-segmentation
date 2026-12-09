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


class DisallowedHostLoggingTests(SimpleTestCase):
    def test_bad_host_logger_goes_nowhere(self):
        logger = logging.getLogger("django.security.DisallowedHost")
        self.assertFalse(logger.propagate)
        self.assertTrue(logger.handlers)
        self.assertTrue(all(isinstance(h, logging.NullHandler) for h in logger.handlers))

    def test_bad_host_header_is_still_rejected(self):
        response = self.client.get("/healthz", HTTP_HOST="evil.example.com")
        self.assertEqual(response.status_code, 400)
