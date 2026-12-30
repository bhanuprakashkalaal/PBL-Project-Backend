from rest_framework import serializers
from .models import Payment

class PaymentSerializer(serializers.ModelSerializer):
    booking_reference = serializers.CharField(source="booking.reference", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id", "booking", "booking_reference", "transaction_ref",
            "amount", "method", "status", "gateway_order_id",
            "gateway_payment_id", "failure_reason", "is_demo",
            "paid_at", "created_at",
        ]
        read_only_fields = fields

class CreatePaymentOrderSerializer(serializers.Serializer):
    booking_id = serializers.IntegerField()
    method = serializers.CharField(required=False, default="demo_upi")

class VerifyPaymentSerializer(serializers.Serializer):
    transaction_ref = serializers.CharField()
    simulate_failure = serializers.BooleanField(required=False, default=False)
    razorpay_payment_id = serializers.CharField(required=False, allow_blank=True, default="")
    razorpay_signature = serializers.CharField(required=False, allow_blank=True, default="")
