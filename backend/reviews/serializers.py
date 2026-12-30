from rest_framework import serializers
from .models import Review

class ReviewSerializer(serializers.ModelSerializer):
    customer_name = serializers.SerializerMethodField()
    hall_name = serializers.CharField(source="hall.name", read_only=True)
    booking_reference = serializers.CharField(source="booking.reference", read_only=True)

    class Meta:
        model = Review
        fields = [
            "id", "booking", "booking_reference", "hall", "hall_name",
            "customer", "customer_name", "rating", "comment",
            "moderation_status", "created_at",
        ]
        read_only_fields = ["id", "hall", "customer", "customer_name", "moderation_status", "created_at"]

    def get_customer_name(self, obj):
        return obj.customer.full_name or obj.customer.email.split("@")[0]

class ReviewCreateSerializer(serializers.Serializer):
    booking_id = serializers.IntegerField()
    rating = serializers.IntegerField(min_value=1, max_value=5)
    comment = serializers.CharField(min_length=5, max_length=1500)
