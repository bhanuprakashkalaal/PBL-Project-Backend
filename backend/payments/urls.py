from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import CreatePaymentOrderView, VerifyPaymentView, PaymentViewSet

router = DefaultRouter()
router.register(r"", PaymentViewSet, basename="payment")

urlpatterns = [
    path("create/", CreatePaymentOrderView.as_view(), name="payment-create"),
    path("verify/", VerifyPaymentView.as_view(), name="payment-verify"),
    path("", include(router.urls)),
]
