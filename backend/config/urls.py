"""Root URL configuration."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/customers/", include("customers.urls")),
    path("api/segmentation/", include("segmentation.urls")),
    path("api/predictions/", include("predictions.urls")),
    path("api/clv/", include("clv.urls")),
    path("api/analytics/", include("analytics.urls")),
]
