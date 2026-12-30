import hmac
import hashlib
import uuid
from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from bookings.models import Booking
from notifications.models import notify_customer
from .models import Payment

@transaction.atomic
def create_payment_order(*, booking_id: int, user, method: str) -> dict:
    booking = Booking.objects.select_for_update().filter(pk=booking_id).first()
    if not booking:
        raise ValidationError("Booking not found.")
    if booking.customer != user and not user.is_admin_user:
        raise ValidationError("You do not have permission to pay for this booking.")
    if booking.status in [Booking.Status.CANCELLED, Booking.Status.REJECTED]:
        raise ValidationError("Cannot initiate payment for a cancelled or rejected booking.")
    if booking.payment_status == Booking.PaymentStatus.PAID:
        raise ValidationError("This booking has already been paid in full.")

    has_live_razorpay = bool(getattr(settings, "RAZORPAY_KEY_ID", "") and getattr(settings, "RAZORPAY_KEY_SECRET", ""))
    is_demo = not (method == Payment.Method.RAZORPAY and has_live_razorpay)
    order_id = f"order_demo_{uuid.uuid4().hex[:12]}" if is_demo else f"order_rzp_{uuid.uuid4().hex[:12]}"

    payment = Payment.objects.create(
        booking=booking,
        amount=booking.total_amount,
        method=method if method in dict(Payment.Method.choices) else Payment.Method.DEMO_UPI,
        status=Payment.Status.INITIATED,
        gateway_order_id=order_id,
        is_demo=is_demo,
    )

    return {
        "payment_id": payment.id,
        "transaction_ref": payment.transaction_ref,
        "booking_id": booking.id,
        "booking_reference": booking.reference,
        "amount": str(payment.amount),
        "currency": "INR",
        "method": payment.method,
        "gateway_order_id": payment.gateway_order_id,
        "is_demo": payment.is_demo,
        "razorpay_key_id": settings.RAZORPAY_KEY_ID if not is_demo else "",
    }

@transaction.atomic
def verify_payment_order(*, transaction_ref: str, user, simulate_failure: bool = False, razorpay_payment_id: str = "", razorpay_signature: str = "") -> Payment:
    payment = Payment.objects.select_for_update().select_related("booking", "booking__customer", "booking__hall").filter(transaction_ref=transaction_ref).first()
    if not payment:
        raise ValidationError("Payment transaction not found.")
    booking = payment.booking
    if booking.customer != user and not user.is_admin_user:
        raise ValidationError("Unauthorized payment verification attempt.")
    if payment.status == Payment.Status.SUCCEEDED:
        return payment

    if simulate_failure:
        payment.status = Payment.Status.FAILED
        payment.failure_reason = "Simulated payment failure requested during demonstration."
        payment.save(update_fields=["status", "failure_reason"])
        notify_customer(
            customer=booking.customer,
            title=f"Payment Failed ({booking.reference})",
            message=f"Payment {payment.transaction_ref} for ₹{payment.amount} did not complete.",
            notif_type="payment",
        )
        return payment

    if not payment.is_demo:
        secret = getattr(settings, "RAZORPAY_KEY_SECRET", "").encode("utf-8")
        payload = f"{payment.gateway_order_id}|{razorpay_payment_id}".encode("utf-8")
        expected_sig = hmac.new(secret, payload, hashlib.sha256).hexdigest()
        if not razorpay_payment_id or not hmac.compare_digest(expected_sig, razorpay_signature or ""):
            payment.status = Payment.Status.FAILED
            payment.failure_reason = "Invalid payment gateway signature."
            payment.save(update_fields=["status", "failure_reason"])
            raise ValidationError("Payment signature verification failed.")
        payment.gateway_payment_id = razorpay_payment_id
    else:
        payment.gateway_payment_id = razorpay_payment_id or f"demo_pay_{uuid.uuid4().hex[:10]}"

    payment.status = Payment.Status.SUCCEEDED
    payment.paid_at = timezone.now()
    payment.save(update_fields=["status", "gateway_payment_id", "paid_at"])

    booking.payment_status = Booking.PaymentStatus.PAID
    if booking.status == Booking.Status.PENDING:
        booking.status = Booking.Status.CONFIRMED
    booking.save(update_fields=["payment_status", "status", "updated_at"])

    notify_customer(
        customer=booking.customer,
        title=f"Booking Confirmed ({booking.reference})",
        message=f"Payment of ₹{payment.amount} ({payment.transaction_ref}) succeeded. Your booking for {booking.hall.name} on {booking.event_date.isoformat()} is confirmed.",
        notif_type="payment",
    )
    return payment
