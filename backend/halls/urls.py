from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import HallViewSet, HallAvailabilityManageView, SmartFinderRecommendationsView

router = DefaultRouter()
router.register(r"", HallViewSet, basename="hall")

urlpatterns = [
    path("recommendations/", SmartFinderRecommendationsView.as_view(), name="hall-recommendations"),
    path("<int:pk>/availability/block/", HallAvailabilityManageView.as_view(), name="hall-availability-block"),
    path("", include(router.urls)),
]
