import io
import qrcode
from django.shortcuts import get_object_or_404
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from accounts.permissions import IsOwnerOrAdmin
from bookings.models import Booking
from notifications.models import notify_customer
from .models import Invitation
from .serializers import InvitationSerializer

class InvitationViewSet(viewsets.ModelViewSet):
    serializer_class = InvitationSerializer
    lookup_field = "code"

    def get_permissions(self):
        if self.action in ["retrieve", "qr"]:
            return [AllowAny()]
        return [IsAuthenticated(), IsOwnerOrAdmin()]

    def get_queryset(self):
        if self.action in ["retrieve", "qr"]:
            return Invitation.objects.select_related("booking", "booking__hall", "booking__customer").all()
        user = self.request.user
        if user.is_admin_user:
            return Invitation.objects.select_related("booking", "booking__hall", "booking__customer").all()
        return Invitation.objects.select_related("booking", "booking__hall").filter(booking__customer=user)

    def create(self, request, *args, **kwargs):
        booking_id = request.data.get("booking_id") or request.data.get("booking")
        if not booking_id:
            return Response({"error": "booking_id is required."}, status=status.HTTP_400_BAD_REQUEST)

        booking = Booking.objects.select_related("hall", "customer").filter(pk=booking_id).first()
        if not booking:
            return Response({"error": "Booking not found."}, status=status.HTTP_404_NOT_FOUND)
        if booking.customer != request.user and not request.user.is_admin_user:
            return Response({"error": "You can only create invitations for your own bookings."}, status=status.HTTP_403_FORBIDDEN)
        if booking.status not in [Booking.Status.CONFIRMED, Booking.Status.COMPLETED]:
            return Response(
                {"error": "Invitations can only be generated for confirmed or completed bookings."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if hasattr(booking, "invitation"):
            inv = booking.invitation
            ser = self.get_serializer(inv, context={"request": request})
            return Response(ser.data, status=status.HTTP_200_OK)

        default_loc = f"{booking.hall.name}, {booking.hall.address or booking.hall.location}, {booking.hall.city}".strip(", ")
        data = {
            "booking": booking.id,
            "event_title": (request.data.get("event_title") or booking.event_name).strip(),
            "event_description": (request.data.get("event_description") or booking.special_requirements or "").strip(),
            "event_date": request.data.get("event_date") or booking.event_date,
            "start_time": request.data.get("start_time") or booking.start_time,
            "end_time": request.data.get("end_time") or booking.end_time,
            "location_text": (request.data.get("location_text") or default_loc).strip(),
            "organizer_name": (request.data.get("organizer_name") or booking.contact_name or request.user.full_name).strip(),
        }
        ser = self.get_serializer(data=data, context={"request": request})
        ser.is_valid(raise_exception=True)
        inv = ser.save()

        notify_customer(
            customer=booking.customer,
            title=f"Invitation Created — {inv.event_title}",
            message=f"Your digital invitation and QR pass for '{inv.event_title}' ({booking.reference}) is ready.",
            notif_type="invitation",
        )
        return Response(self.get_serializer(inv, context={"request": request}).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="qr")
    def qr(self, request, code=None):
        inv = get_object_or_404(Invitation, code=code)
        # Encode only the non-sensitive invitation token / public pass reference
        payload = f"BOOKMYHALL-INV:{inv.code}"
        qr_img = qrcode.make(payload)
        buf = io.BytesIO()
        qr_img.save(buf, format="PNG")
        buf.seek(0)
        resp = HttpResponse(buf.getvalue(), content_type="image/png")
        if request.query_params.get("download") in ("1", "true"):
            resp["Content-Disposition"] = f'attachment; filename="invitation-{inv.code}.png"'
        return resp
