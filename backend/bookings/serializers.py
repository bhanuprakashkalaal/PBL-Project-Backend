from decimal import Decimal
from django.utils.dateparse import parse_date, parse_time
from rest_framework import serializers
from halls.serializers import HallSerializer
from .models import Booking

class BookingSerializer(serializers.ModelSerializer):
    hall_detail = HallSerializer(source="hall", read_only=True)
    customer_email = serializers.EmailField(source="customer.email", read_only=True)
    customer_name = serializers.CharField(source="customer.full_name", read_only=True)
    has_invitation = serializers.SerializerMethodField()
    invitation_code = serializers.SerializerMethodField()
    has_review = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = [
            "id", "reference", "customer", "customer_email", "customer_name",
            "hall", "hall_detail", "event_name", "event_type", "event_date",
            "start_time", "end_time", "guest_count",
            "contact_name", "contact_phone", "contact_email", "special_requirements",
            "rental_amount", "additional_charges", "cleaning_fee", "equipment_fee",
            "tax_amount", "deposit_amount", "total_amount",
            "status", "payment_status", "admin_notes",
            "has_invitation", "invitation_code", "has_review",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "reference", "customer", "rental_amount", "additional_charges",
            "cleaning_fee", "equipment_fee", "tax_amount", "deposit_amount", "total_amount",
            "status", "payment_status", "created_at", "updated_at",
        ]

    def get_has_invitation(self, obj):
        return hasattr(obj, "invitation")

    def get_invitation_code(self, obj):
        inv = getattr(obj, "invitation", None)
        return str(inv.code) if inv else None

    def get_has_review(self, obj):
        return hasattr(obj, "review")

class BookingCreateSerializer(serializers.Serializer):
    hall_id = serializers.IntegerField()
    event_name = serializers.CharField(max_length=200)
    event_type = serializers.CharField(max_length=100, required=False, default="Community Event")
    event_date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    guest_count = serializers.IntegerField(min_value=1)
    contact_name = serializers.CharField(max_length=150)
    contact_phone = serializers.CharField(max_length=30)
    contact_email = serializers.EmailField()
    special_requirements = serializers.CharField(required=False, allow_blank=True, default="")
    include_equipment = serializers.BooleanField(required=False, default=False)
    extra_services = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=Decimal("0.00"))

    def validate(self, attrs):
        if attrs["end_time"] <= attrs["start_time"]:
            raise serializers.ValidationError({"end_time": "End time must be after start time."})
        return attrs

class EstimateRequestSerializer(serializers.Serializer):
    hall_id = serializers.IntegerField()
    event_date = serializers.CharField()
    start_time = serializers.CharField()
    end_time = serializers.CharField()
    include_equipment = serializers.BooleanField(required=False, default=False)
    extra_services = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=Decimal("0.00"))

    def validate(self, attrs):
        d = parse_date(attrs["event_date"])
        st = parse_time(attrs["start_time"])
        et = parse_time(attrs["end_time"])
        if not d or not st or not et:
            raise serializers.ValidationError("Provide valid event_date (YYYY-MM-DD), start_time (HH:MM), and end_time (HH:MM).")
        attrs["parsed_date"] = d
        attrs["parsed_start"] = st
        attrs["parsed_end"] = et
        return attrs
