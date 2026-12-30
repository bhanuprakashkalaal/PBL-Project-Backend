from rest_framework import serializers
from .models import Invitation

class InvitationSerializer(serializers.ModelSerializer):
    booking_reference = serializers.CharField(source="booking.reference", read_only=True)
    hall_name = serializers.CharField(source="booking.hall.name", read_only=True)
    qr_url = serializers.SerializerMethodField()

    class Meta:
        model = Invitation
        fields = [
            "id", "code", "booking", "booking_reference", "hall_name",
            "event_title", "event_description", "event_date",
            "start_time", "end_time", "location_text", "organizer_name",
            "qr_url", "created_at",
        ]
        read_only_fields = ["id", "code", "qr_url", "created_at"]

    def get_qr_url(self, obj):
        request = self.context.get("request")
        path = f"/api/invitations/{obj.code}/qr/"
        return request.build_absolute_uri(path) if request else path
