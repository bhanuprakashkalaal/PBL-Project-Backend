from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from accounts.permissions import IsOwnerOrAdmin
from .models import Payment
from .serializers import PaymentSerializer, CreatePaymentOrderSerializer, VerifyPaymentSerializer
from .services import create_payment_order, verify_payment_order

class CreatePaymentOrderView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        ser = CreatePaymentOrderSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            order_info = create_payment_order(
                booking_id=ser.validated_data["booking_id"],
                user=request.user,
                method=ser.validated_data["method"],
            )
        except DjangoValidationError as exc:
            return Response({"error": exc.messages[0] if exc.messages else str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(order_info, status=status.HTTP_201_CREATED)

class VerifyPaymentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        ser = VerifyPaymentSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        try:
            payment = verify_payment_order(
                transaction_ref=d["transaction_ref"],
                user=request.user,
                simulate_failure=d["simulate_failure"],
                razorpay_payment_id=d["razorpay_payment_id"],
                razorpay_signature=d["razorpay_signature"],
            )
        except DjangoValidationError as exc:
            return Response({"error": exc.messages[0] if exc.messages else str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PaymentSerializer(payment).data)

class PaymentViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated, IsOwnerOrAdmin]

    def get_queryset(self):
        if self.request.user.is_admin_user:
            return Payment.objects.select_related("booking", "booking__customer").all()
        return Payment.objects.select_related("booking").filter(booking__customer=self.request.user)
