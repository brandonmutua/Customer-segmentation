from django.urls import path, re_path

from .views import CustomerDetailView, CustomerListView

urlpatterns = [
    path("", CustomerListView.as_view(), name="customer-list"),
    # Warehouse IDs are 32 lowercase hex characters; anything else is a 404 before the view runs.
    re_path(
        r"^(?P<customer_id>[0-9a-f]{32})/$",
        CustomerDetailView.as_view(),
        name="customer-detail",
    ),
]