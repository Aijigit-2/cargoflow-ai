from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import InvoiceViewSet, PlanListView, PlanRequestView, SubscriptionView

router = SimpleRouter()
router.register("invoices", InvoiceViewSet, basename="invoice")

urlpatterns = [
    path("subscription/", SubscriptionView.as_view(), name="billing-subscription"),
    path("plans/", PlanListView.as_view(), name="billing-plans"),
    path("request-change/", PlanRequestView.as_view(), name="billing-request-change"),
    *router.urls,
]
