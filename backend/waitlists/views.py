from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from accounts.permissions import IsOwnerOrAdmin
from halls.models import Hall
from notifications.models import notify_customer
from .models import Waitlist
from .serializers import WaitlistSerializer

class WaitlistViewSet(viewsets.ModelViewSet):
    serializer_class = WaitlistSerializer
    permission_classes = [IsAuthenticated, IsOwnerOrAdmin]

    def get_queryset(self):
        if self.request.user.is_admin_user:
            return Waitlist.objects.select_related("hall", "customer").all()
        return Waitlist.objects.select_related("hall", "customer").filter(customer=self.request.user)

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        hall = Hall.objects.filter(pk=d["hall"].id, is_active=True).first()
        if not hall:
            return Response({"error": "Hall not found or inactive."}, status=status.HTTP_404_NOT_FOUND)

        duplicate = Waitlist.objects.filter(
            customer=request.user,
            hall=hall,
            requested_date=d["requested_date"],
            start_time=d["start_time"],
            end_time=d["end_time"],
            status__in=[Waitlist.Status.WAITING, Waitlist.Status.NOTIFIED],
        ).exists()
        if duplicate:
            return Response(
                {"error": "You already have an active waitlist request for this hall and time slot."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        current_max = (
            Waitlist.objects.filter(
                hall=hall,
                requested_date=d["requested_date"],
                status__in=[Waitlist.Status.WAITING, Waitlist.Status.NOTIFIED],
            ).count()
        )
        entry = Waitlist.objects.create(
            customer=request.user,
            hall=hall,
            requested_date=d["requested_date"],
            start_time=d["start_time"],
            end_time=d["end_time"],
            position=current_max + 1,
            status=Waitlist.Status.WAITING,
        )
        notify_customer(
            customer=request.user,
            title=f"Joined Waitlist (#{entry.position}) — {hall.name}",
            message=f"You are #{entry.position} on the waitlist for {hall.name} on {entry.requested_date.isoformat()} ({entry.start_time.strftime('%H:%M')} - {entry.end_time.strftime('%H:%M')}).",
            notif_type="waitlist",
        )
        return Response(self.get_serializer(entry).data, status=status.HTTP_201_CREATED)

    def perform_destroy(self, instance):
        if instance.status in [Waitlist.Status.WAITING, Waitlist.Status.NOTIFIED]:
            instance.status = Waitlist.Status.CANCELLED
            instance.save(update_fields=["status"])
        else:
            instance.delete()
