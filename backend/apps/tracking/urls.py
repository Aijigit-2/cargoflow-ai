from django.urls import path
from rest_framework.routers import SimpleRouter

from .portal_views import PortalMeView, PortalShipmentViewSet
from .views import (
    CustomerPortalAccessView,
    CustomerPortalInvitationView,
    CustomerPortalMemberView,
    PublicTrackingView,
    ShipmentTrackingLinkView,
)

public_urlpatterns = [path("<str:token>/", PublicTrackingView.as_view(), name="public-tracking")]

portal_router = SimpleRouter()
portal_router.register("shipments", PortalShipmentViewSet, basename="portal-shipment")
portal_urlpatterns = [path("me/", PortalMeView.as_view(), name="portal-me"), *portal_router.urls]

staff_urlpatterns = [
    path("shipments/<int:pk>/tracking-link/", ShipmentTrackingLinkView.as_view(), name="shipment-tracking-link"),
    path("customers/<int:pk>/portal-access/", CustomerPortalAccessView.as_view(), name="customer-portal-access"),
    path(
        "customers/<int:pk>/portal-access/members/<int:member_id>/",
        CustomerPortalMemberView.as_view(),
        name="customer-portal-member",
    ),
    path(
        "customers/<int:pk>/portal-access/invitations/<int:invitation_id>/",
        CustomerPortalInvitationView.as_view(),
        name="customer-portal-invitation",
    ),
]
