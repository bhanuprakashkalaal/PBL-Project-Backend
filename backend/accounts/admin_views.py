from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from accounts.permissions import IsAdminRole
from accounts.serializers import UserSerializer
from bookings.models import Booking
from bookings.serializers import BookingSerializer
from bookings.services import cancel_booking_atomic
from halls.models import Hall
from notifications.models import notify_customer
from payments.models import Payment
from reviews.models import Review
from reviews.serializers import ReviewSerializer
from waitlists.models import Waitlist
from waitlists.serializers import WaitlistSerializer

User = get_user_model()

class AdminOverviewView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        total_halls = Hall.objects.count()
        active_halls = Hall.objects.filter(is_active=True).count()
        total_customers = User.objects.filter(role=User.Role.CUSTOMER).count()
        total_bookings = Booking.objects.count()
        pending_bookings = Booking.objects.filter(status=Booking.Status.PENDING).count()
        confirmed_bookings = Booking.objects.filter(status=Booking.Status.CONFIRMED).count()
        revenue_agg = Payment.objects.filter(status=Payment.Status.SUCCEEDED).aggregate(total=Sum("amount"))
        revenue = str(revenue_agg["total"] or "0.00")

        recent_bookings = BookingSerializer(
            Booking.objects.select_related("hall", "customer")[:10],
            many=True,
            context={"request": request},
        ).data
        all_bookings = BookingSerializer(
            Booking.objects.select_related("hall", "customer")[:50],
            many=True,
            context={"request": request},
        ).data
        pending_reviews = ReviewSerializer(
            Review.objects.select_related("hall", "customer", "booking").filter(moderation_status=Review.ModerationStatus.PENDING),
            many=True,
        ).data
        all_reviews = ReviewSerializer(
            Review.objects.select_related("hall", "customer", "booking")[:50],
            many=True,
        ).data
        waitlists = WaitlistSerializer(
            Waitlist.objects.select_related("hall", "customer")[:50],
            many=True,
        ).data

        return Response({
            "metrics": {
                "total_halls": total_halls,
                "active_halls": active_halls,
                "total_customers": total_customers,
                "total_bookings": total_bookings,
                "pending_bookings": pending_bookings,
                "confirmed_bookings": confirmed_bookings,
                "revenue": revenue,
            },
            "recent_bookings": recent_bookings,
            "bookings": all_bookings,
            "pending_reviews": pending_reviews,
            "reviews": all_reviews,
            "waitlists": waitlists,
        })

class AdminBookingDecisionView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        booking = Booking.objects.select_related("hall", "customer").filter(pk=pk).first()
        if not booking:
            return Response({"error": "Booking not found."}, status=status.HTTP_404_NOT_FOUND)
        action_name = (request.data or {}).get("action", "").lower()
        notes = (request.data or {}).get("notes", "")

        if action_name == "approve":
            booking.status = Booking.Status.CONFIRMED
            if notes:
                booking.admin_notes = notes
            booking.save(update_fields=["status", "admin_notes", "updated_at"])
            notify_customer(
                customer=booking.customer,
                title=f"Booking Approved ({booking.reference})",
                message=f"Your booking for {booking.hall.name} on {booking.event_date.isoformat()} has been approved.",
                notif_type="booking",
            )
            return Response(BookingSerializer(booking, context={"request": request}).data)

        if action_name == "reject":
            booking.status = Booking.Status.REJECTED
            if notes:
                booking.admin_notes = notes
            booking.save(update_fields=["status", "admin_notes", "updated_at"])
            notify_customer(
                customer=booking.customer,
                title=f"Booking Rejected ({booking.reference})",
                message=f"Your booking request for {booking.hall.name} on {booking.event_date.isoformat()} was rejected. {notes}",
                notif_type="booking",
            )
            return Response(BookingSerializer(booking, context={"request": request}).data)

        if action_name == "complete":
            booking.status = Booking.Status.COMPLETED
            booking.save(update_fields=["status", "updated_at"])
            notify_customer(
                customer=booking.customer,
                title=f"Event Completed ({booking.reference})",
                message=f"Thank you for hosting at {booking.hall.name}. You can now submit a review for your booking.",
                notif_type="review",
            )
            return Response(BookingSerializer(booking, context={"request": request}).data)

        if action_name == "cancel":
            cancel_booking_atomic(booking, request.user, reason=notes)
            return Response(BookingSerializer(booking, context={"request": request}).data)

        return Response({"error": "Invalid action. Use approve, reject, complete, or cancel."}, status=status.HTTP_400_BAD_REQUEST)

class AdminReviewModerateView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        review = Review.objects.select_related("customer", "hall").filter(pk=pk).first()
        if not review:
            return Response({"error": "Review not found."}, status=status.HTTP_404_NOT_FOUND)
        decision = (request.data or {}).get("status", "").lower()
        if decision not in [Review.ModerationStatus.APPROVED, Review.ModerationStatus.REJECTED]:
            return Response({"error": "Status must be 'approved' or 'rejected'."}, status=status.HTTP_400_BAD_REQUEST)
        review.moderation_status = decision
        review.save(update_fields=["moderation_status"])
        notify_customer(
            customer=review.customer,
            title=f"Review {decision.title()} — {review.hall.name}",
            message=f"Your review for {review.hall.name} was marked as {decision}.",
            notif_type="review",
        )
        return Response(ReviewSerializer(review).data)

class AdminCustomerListView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        customers = User.objects.filter(role=User.Role.CUSTOMER).order_by("-created_at")
        return Response(UserSerializer(customers, many=True).data)

class AdminCustomerToggleActiveView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        user = User.objects.filter(pk=pk).first()
        if not user:
            return Response({"error": "Customer not found."}, status=status.HTTP_404_NOT_FOUND)
        user.is_active = not user.is_active
        user.save(update_fields=["is_active"])
        return Response(UserSerializer(user).data)

class AdminWaitlistNotifyView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        entry = Waitlist.objects.select_related("customer", "hall").filter(pk=pk).first()
        if not entry:
            return Response({"error": "Waitlist entry not found."}, status=status.HTTP_404_NOT_FOUND)
        entry.status = Waitlist.Status.NOTIFIED
        entry.notified_at = timezone.now()
        entry.save(update_fields=["status", "notified_at"])
        notify_customer(
            customer=entry.customer,
            title=f"Slot Update for {entry.hall.name}",
            message=f"You have been notified regarding availability for {entry.hall.name} on {entry.requested_date.isoformat()}.",
            notif_type="waitlist",
        )
        return Response(WaitlistSerializer(entry).data)
