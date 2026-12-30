from rest_framework import serializers
from .models import Waitlist

class WaitlistSerializer(serializers.ModelSerializer):
    hall_name = serializers.CharField(source="hall.name", read_only=True)
    hall_location = serializers.CharField(source="hall.location", read_only=True)
    customer_email = serializers.EmailField(source="customer.email", read_only=True)

    class Meta:
        model = Waitlist
        fields = [
            "id", "customer", "customer_email", "hall", "hall_name", "hall_location",
            "requested_date", "start_time", "end_time", "position",
            "status", "notified_at", "created_at",
        ]
        read_only_fields = ["id", "customer", "position", "status", "notified_at", "created_at"]

    def validate(self, attrs):
        if attrs["end_time"] <= attrs["start_time"]:
            raise serializers.ValidationError({"end_time": "End time must be after start time."})
        return attrs
