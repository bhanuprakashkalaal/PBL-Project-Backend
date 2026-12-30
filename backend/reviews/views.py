from rest_framework import status, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from bookings.models import Booking
from notifications.models import notify_customer
from .models import Review
from .serializers import ReviewSerializer, ReviewCreateSerializer

class ReviewViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewSerializer

    def get_permissions(self):
        if self.action in ["list", "retrieve"]:
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_queryset(self):
        hall_id = self.request.query_params.get("hall_id") or self.request.query_params.get("hall")
        if self.request.user and self.request.user.is_authenticated and self.request.user.is_admin_user and self.request.query_params.get("all") == "1":
            qs = Review.objects.select_related("hall", "customer", "booking").all()
        else:
            qs = Review.objects.select_related("hall", "customer", "booking").filter(moderation_status=Review.ModerationStatus.APPROVED)
        if hall_id and str(hall_id).isdigit():
            qs = qs.filter(hall_id=int(hall_id))
        return qs

    def create(self, request, *args, **kwargs):
        ser = ReviewCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data

        booking = Booking.objects.select_related("hall", "customer").filter(pk=d["booking_id"]).first()
        if not booking:
            return Response({"error": "Booking not found."}, status=status.HTTP_404_NOT_FOUND)
        if booking.customer != request.user:
            return Response({"error": "You can only review your own bookings."}, status=status.HTTP_403_FORBIDDEN)
        if booking.status != Booking.Status.COMPLETED:
            return Response({"error": "Reviews can only be submitted for completed bookings."}, status=status.HTTP_400_BAD_REQUEST)
        if hasattr(booking, "review"):
            return Response({"error": "A review has already been submitted for this booking."}, status=status.HTTP_400_BAD_REQUEST)

        review = Review.objects.create(
            booking=booking,
            hall=booking.hall,
            customer=request.user,
            rating=d["rating"],
            comment=d["comment"].strip(),
            moderation_status=Review.ModerationStatus.PENDING,
        )
        notify_customer(
            customer=request.user,
            title=f"Review Submitted for {booking.hall.name}",
            message="Thank you! Your review has been submitted and is awaiting moderation.",
            notif_type="review",
        )
        return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)
