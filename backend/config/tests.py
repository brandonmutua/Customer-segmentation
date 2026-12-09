import json
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase
from rest_framework.test import APISimpleTestCase

from clv import services as clv_services
from config import api_errors
from predictions import services as prediction_services


class ErrorFormatTests(APISimpleTestCase):
    def test_validation_errors_use_the_common_format(self):
        response = self.client.get("/api/clv/?limit=0&tier=Nonsense")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "validation_error")
        self.assertEqual(response.data["detail"], "Invalid request parameters.")
        self.assertEqual(sorted(response.data["errors"]), ["limit", "tier"])

    def test_not_found_uses_the_common_format(self):
        with patch("customers.services.get_customer_detail", return_value=None):
            response = self.client.get("/api/customers/" + "0" * 32 + "/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data, {"detail": "Customer not found.", "code": "not_found"})

    def test_method_not_allowed(self):
        response = self.client.post("/api/clv/")
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response.data["code"], "method_not_allowed")

    def test_service_unavailable_has_a_code(self):
        with patch("clv.services.list_clv", side_effect=clv_services.CLVUnavailable("x")):
            with self.assertLogs("clv.views", level="ERROR"):
                response = self.client.get("/api/clv/")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data["code"], "service_unavailable")

    def test_unknown_snapshot_has_a_code_and_keeps_its_dates(self):
        error = prediction_services.SnapshotNotFound(["2018-03-01"])
        with patch("predictions.services.resolve_snapshot", side_effect=error):
            response = self.client.get("/api/predictions/repeat-purchase/?snapshot=2018-09-01")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "unknown_snapshot")
        self.assertEqual(response.data["available_snapshots"], ["2018-03-01"])

    def test_unexpected_error_returns_a_safe_500(self):
        with patch("clv.services.list_clv", side_effect=RuntimeError("secret internal detail")):
            with self.assertLogs("config.api_errors", level="ERROR"):
                response = self.client.get("/api/clv/")
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.data["code"], "server_error")
        self.assertNotIn("secret", json.dumps(response.data))


class NotFoundAndServerErrorViewTests(SimpleTestCase):
    def test_unknown_api_path_returns_json_404(self):
        response = self.client.get("/api/nothing-here/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertEqual(response.json()["code"], "not_found")

    def test_unknown_non_api_path_keeps_the_normal_page(self):
        response = self.client.get("/nothing-here/")
        self.assertEqual(response.status_code, 404)
        self.assertNotIn("application/json", response["Content-Type"])

    def test_json_server_error_for_api_paths(self):
        response = api_errors.json_server_error(RequestFactory().get("/api/anything/"))
        self.assertEqual(response.status_code, 500)
        self.assertEqual(json.loads(response.content)["code"], "server_error")

    def test_normal_server_error_page_elsewhere(self):
        response = api_errors.json_server_error(RequestFactory().get("/somewhere/"))
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("application/json", response["Content-Type"])
