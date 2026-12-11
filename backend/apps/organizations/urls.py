from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import CurrentOrganizationView, InvitationViewSet, MemberViewSet

router = SimpleRouter()
router.register("members", MemberViewSet, basename="member")
router.register("invitations", InvitationViewSet, basename="invitation")

urlpatterns = [
    path("current/", CurrentOrganizationView.as_view(), name="organization-current"),
    *router.urls,
]
