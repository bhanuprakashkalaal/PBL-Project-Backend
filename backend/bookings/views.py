from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from accounts.permissions import IsOwnerOrAdmin
from halls.models import Hall
from waitlists.serializers import WaitlistSerializer
from .models import Booking
from .serializers import BookingSerializer, BookingCreateSerializer, EstimateRequestSerializer
from .services import calculate_booking_breakdown, create_booking_atomic, cancel_booking_atomic


class BookingViewSet(viewsets.ModelViewSet):
    serializer_class = BookingSerializer

    def get_permissions(self):
        if self.action in ["retrieve", "update", "partial_update", "destroy", "cancel"]:
            return [IsAuthenticated(), IsOwnerOrAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        if user.is_admin_user:
            qs = Booking.objects.select_related("hall", "customer").all()
        else:
            qs = Booking.objects.select_related("hall", "customer").filter(customer=user)

        status_filter = (self.request.query_params.get("status") or "").strip().lower()
        if status_filter and status_filter != "all":
            qs = qs.filter(status=status_filter)

        hall_param = self.request.query_params.get("hall") or self.request.query_params.get("hall_id")
        if hall_param:
            qs = qs.filter(hall_id=hall_param)

        date_param = self.request.query_params.get("date") or self.request.query_params.get("event_date")
        if date_param:
            qs = qs.filter(event_date=date_param)

        return qs

    def create(self, request, *args, **kwargs):
        ser = BookingCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        try:
            result = create_booking_atomic(
                customer=request.user,
                hall_id=d["hall_id"],
                event_name=d["event_name"],
                event_type=d["event_type"],
                event_date=d["event_date"],
                start_time=d["start_time"],
                end_time=d["end_time"],
                guest_count=d["guest_count"],
                contact_name=d["contact_name"],
                contact_phone=d["contact_phone"],
                contact_email=d["contact_email"],
                special_requirements=d["special_requirements"],
                include_equipment=d["include_equipment"],
                extra_services=d["extra_services"],
            )
        except DjangoValidationError as exc:
            return Response(
                {"error": exc.messages[0] if exc.messages else str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if result.get("waitlisted"):
            entry_data = WaitlistSerializer(result["waitlist_entry"], context={"request": request}).data
            return Response(
                {
                    "waitlisted": True,
                    "already_waitlisted": result.get("already_waitlisted", False),
                    "message": result.get("reason", "Converted to waitlist."),
                    "waitlist": entry_data,
                },
                status=status.HTTP_201_CREATED,
            )

        out = BookingSerializer(result["booking"], context={"request": request}).data
        out["waitlisted"] = False
        return Response(out, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        booking = self.get_object()
        reason = (request.data or {}).get("reason", "")
        try:
            updated = cancel_booking_atomic(booking, request.user, reason=reason)
        except DjangoValidationError as exc:
            return Response(
                {"error": exc.messages[0] if exc.messages else str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(BookingSerializer(updated, context={"request": request}).data)


class BookingEstimateView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        ser = EstimateRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        hall = Hall.objects.filter(pk=d["hall_id"], is_active=True).first()
        if not hall:
            return Response({"error": "Hall not found."}, status=status.HTTP_404_NOT_FOUND)
        try:
            breakdown = calculate_booking_breakdown(
                hall=hall,
                event_date=d["parsed_date"],
                start_time=d["parsed_start"],
                end_time=d["parsed_end"],
                include_equipment=d["include_equipment"],
                extra_services=d["extra_services"],
            )
        except DjangoValidationError as exc:
            return Response(
                {"error": exc.messages[0] if exc.messages else str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response({
            "hall_id": hall.id,
            "hall_name": hall.name,
            **{k: (str(v) if hasattr(v, "quantize") else v) for k, v in breakdown.items()},
        })
