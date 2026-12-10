from rest_framework.routers import SimpleRouter

from .views import WarehouseLocationViewSet, WarehouseShipmentViewSet

router = SimpleRouter()
router.register("locations", WarehouseLocationViewSet, basename="warehouse-location")
router.register("shipments", WarehouseShipmentViewSet, basename="warehouse-shipment")
urlpatterns = router.urls
