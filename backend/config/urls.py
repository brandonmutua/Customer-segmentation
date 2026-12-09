"""Root URL configuration.

There is deliberately no admin site: the API is read-only and has no users, so exposing
/admin/ publicly would only add attack surface.
"""

from django.urls import include, path

from config.health import healthz

from config.health import healthz

urlpatterns = [
    path("healthz", healthz, name="healthz"),
    path("healthz", healthz, name="healthz"),
    path("api/customers/", include("customers.urls")),
    path("api/segmentation/", include("segmentation.urls")),
    path("api/predictions/", include("predictions.urls")),
    path("api/clv/", include("clv.urls")),
    path("api/analytics/", include("analytics.urls")),
]

handler404 = "config.api_errors.json_not_found"
handler500 = "config.api_errors.json_server_error"
