from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import BookingViewSet, BookingEstimateView

router = DefaultRouter()
router.register(r"", BookingViewSet, basename="booking")

urlpatterns = [
    path("estimate/", BookingEstimateView.as_view(), name="booking-estimate"),
    path("", include(router.urls)),
]
