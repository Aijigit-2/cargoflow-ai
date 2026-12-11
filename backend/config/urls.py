from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.tracking import urls as tracking_urls

api_v1 = [
    path("", include("apps.core.urls")),
    path("auth/", include("apps.accounts.urls")),
    path("organizations/", include("apps.organizations.urls")),
    *tracking_urls.staff_urlpatterns,
    path("customers/", include("apps.customers.urls")),
    path("shipments/", include("apps.shipments.urls")),
    path("warehouse/", include("apps.warehouse.urls")),
    path("trips/", include("apps.trips.urls")),
    path("documents/", include("apps.documents.urls")),
    path("portal/", include(tracking_urls.portal_urlpatterns)),
    path("tracking/", include(tracking_urls.public_urlpatterns)),
    path("notifications/", include("apps.notifications.urls")),
    path("analytics/", include("apps.analytics.urls")),
    path("billing/", include("apps.billing.urls")),
    path("audit/", include("apps.audit.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]
