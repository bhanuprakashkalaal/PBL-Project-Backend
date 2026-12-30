from django.db.models import Avg, Count
from rest_framework import serializers
from .models import Hall, HallAvailability

class HallSerializer(serializers.ModelSerializer):
    average_rating = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = Hall
        fields = [
            "id", "name", "description", "location", "address", "city",
            "capacity", "hourly_price", "min_booking_hours",
            "opening_time", "closing_time", "facilities",
            "accessibility_info", "sustainability_info", "eco_score",
            "image", "image_url", "image_url_fallback", "is_active",
            "average_rating", "review_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_average_rating(self, obj):
        agg = obj.reviews.filter(moderation_status="approved").aggregate(avg=Avg("rating"))
        return round(float(agg["avg"]), 1) if agg["avg"] is not None else None

    def get_review_count(self, obj):
        return obj.reviews.filter(moderation_status="approved").count()

    def get_image_url(self, obj):
        request = self.context.get("request")
        if obj.image and hasattr(obj.image, "url"):
            return request.build_absolute_uri(obj.image.url) if request else obj.image.url
        return obj.image_url_fallback or "assets/images/hero-hall.png"

    def validate_facilities(self, value):
        if isinstance(value, str):
            return [x.strip() for x in value.split(",") if x.strip()]
        if not isinstance(value, list):
            raise serializers.ValidationError("Facilities must be a list of strings.")
        return [str(x).strip() for x in value if str(x).strip()]

    def validate(self, attrs):
        opening = attrs.get("opening_time", getattr(self.instance, "opening_time", None))
        closing = attrs.get("closing_time", getattr(self.instance, "closing_time", None))
        if opening and closing and closing <= opening:
            raise serializers.ValidationError({"closing_time": "Closing time must be after opening time."})
        return attrs

class HallAvailabilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = HallAvailability
        fields = ["id", "hall", "date", "start_time", "end_time", "status", "block_reason"]
        read_only_fields = ["id"]
