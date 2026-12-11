from rest_framework.routers import SimpleRouter

from .views import ShipmentViewSet

router = SimpleRouter()
router.register("", ShipmentViewSet, basename="shipment")
urlpatterns = router.urls
