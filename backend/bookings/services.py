from datetime import datetime, date, time
from decimal import Decimal, ROUND_HALF_UP
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from halls.models import Hall, HallAvailability
from notifications.models import notify_customer
from waitlists.models import Waitlist
from .models import Booking

TAX_RATE = Decimal("0.18")
CLEANING_FEE = Decimal("1500.00")
EQUIPMENT_PER_HOUR = Decimal("500.00")
DEPOSIT_RATE = Decimal("0.20")

MIN_BOOKING_HOURS = Decimal("4")
MAX_BOOKING_HOURS = Decimal("8")


def _q(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_booking_breakdown(
    hall: Hall,
    event_date: date,
    start_time: time,
    end_time: time,
    include_equipment: bool = False,
    extra_services: Decimal = Decimal("0.00"),
) -> dict:
    start_dt = datetime.combine(event_date, start_time)
    end_dt = datetime.combine(event_date, end_time)
    if end_dt <= start_dt:
        raise ValidationError("End time must be after start time.")

    hours = Decimal((end_dt - start_dt).total_seconds()) / Decimal("3600")
    effective_min = max(MIN_BOOKING_HOURS, Decimal(hall.min_booking_hours or 4))

    if hours < effective_min:
        raise ValidationError(
            f"Minimum booking duration for {hall.name} is {int(effective_min)} hours."
        )
    if hours > MAX_BOOKING_HOURS:
        raise ValidationError(
            f"Maximum booking duration is {int(MAX_BOOKING_HOURS)} hours."
        )

    rental = _q(Decimal(hall.hourly_price) * hours)
    equipment = _q(EQUIPMENT_PER_HOUR * hours) if include_equipment else Decimal("0.00")
    extra = _q(Decimal(str(extra_services or "0.00")))
    if extra < Decimal("0.00"):
        raise ValidationError("Additional service charges cannot be negative.")

    additional = _q(CLEANING_FEE + equipment + extra)
    taxable_subtotal = _q(rental + additional)
    tax = _q(taxable_subtotal * TAX_RATE)
    deposit = _q(rental * DEPOSIT_RATE)
    total = _q(taxable_subtotal + tax + deposit)

    return {
        "hours": float(hours),
        "hourly_price": _q(Decimal(hall.hourly_price)),
        "rental_amount": rental,
        "cleaning_fee": CLEANING_FEE,
        "equipment_fee": equipment,
        "extra_services": extra,
        "additional_charges": additional,
        "tax_rate_percent": 18,
        "tax_amount": tax,
        "deposit_amount": deposit,
        "total_amount": total,
    }


def _enqueue_waitlist_entry(
    *,
    customer,
    hall: Hall,
    requested_date: date,
    start_time: time,
    end_time: time,
) -> tuple[Waitlist, bool]:
    existing = Waitlist.objects.filter(
        customer=customer,
        hall=hall,
        requested_date=requested_date,
        start_time=start_time,
        end_time=end_time,
        status__in=[Waitlist.Status.WAITING, Waitlist.Status.NOTIFIED],
    ).first()
    if existing:
        return existing, False

    current_max = Waitlist.objects.filter(
        hall=hall,
        requested_date=requested_date,
        status__in=[Waitlist.Status.WAITING, Waitlist.Status.NOTIFIED],
    ).count()

    entry = Waitlist.objects.create(
        customer=customer,
        hall=hall,
        requested_date=requested_date,
        start_time=start_time,
        end_time=end_time,
        position=current_max + 1,
        status=Waitlist.Status.WAITING,
    )
    notify_customer(
        customer=customer,
        title=f"Joined Waitlist (#{entry.position}) — {hall.name}",
        message=(
            f"Requested slot was already taken, so you were added at #{entry.position} on the waitlist "
            f"for {hall.name} on {requested_date.isoformat()} "
            f"({start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')})."
        ),
        notif_type="waitlist",
    )
    return entry, True


@transaction.atomic
def create_booking_atomic(
    *,
    customer,
    hall_id: int,
    event_name: str,
    event_type: str,
    event_date: date,
    start_time: time,
    end_time: time,
    guest_count: int,
    contact_name: str,
    contact_phone: str,
    contact_email: str,
    special_requirements: str = "",
    include_equipment: bool = False,
    extra_services: Decimal = Decimal("0.00"),
) -> dict:
    now_local = timezone.localtime()
    start_dt = datetime.combine(event_date, start_time)
    if start_dt <= now_local.replace(tzinfo=None):
        raise ValidationError("Bookings cannot be created for past dates or times.")

    hall = Hall.objects.select_for_update().filter(pk=hall_id, is_active=True).first()
    if not hall:
        raise ValidationError("Selected hall is not available or inactive.")

    if guest_count < 1 or guest_count > hall.capacity:
        raise ValidationError(f"Guest count must be between 1 and {hall.capacity}.")

    if start_time < hall.opening_time or end_time > hall.closing_time:
        raise ValidationError(
            f"Booking time must be within hall operating hours "
            f"({hall.opening_time.strftime('%H:%M')} - {hall.closing_time.strftime('%H:%M')})."
        )

    breakdown = calculate_booking_breakdown(
        hall=hall,
        event_date=event_date,
        start_time=start_time,
        end_time=end_time,
        include_equipment=include_equipment,
        extra_services=extra_services,
    )

    blocked = HallAvailability.objects.filter(
        hall=hall,
        date=event_date,
        status__in=[HallAvailability.Status.BLOCKED, HallAvailability.Status.MAINTENANCE],
        start_time__lt=end_time,
        end_time__gt=start_time,
    ).exists()
    if blocked:
        entry, created = _enqueue_waitlist_entry(
            customer=customer,
            hall=hall,
            requested_date=event_date,
            start_time=start_time,
            end_time=end_time,
        )
        return {
            "waitlisted": True,
            "already_waitlisted": not created,
            "reason": "Selected time slot is blocked/maintenance; automatically added to waitlist.",
            "waitlist_entry": entry,
        }

    overlap = Booking.objects.select_for_update().filter(
        hall=hall,
        event_date=event_date,
        status__in=[Booking.Status.PENDING, Booking.Status.CONFIRMED],
        start_time__lt=end_time,
        end_time__gt=start_time,
    ).exists()
    if overlap:
        entry, created = _enqueue_waitlist_entry(
            customer=customer,
            hall=hall,
            requested_date=event_date,
            start_time=start_time,
            end_time=end_time,
        )
        return {
            "waitlisted": True,
            "already_waitlisted": not created,
            "reason": "Selected time slot is already booked; automatically converted to waitlist.",
            "waitlist_entry": entry,
        }

    booking = Booking.objects.create(
        customer=customer,
        hall=hall,
        event_name=event_name.strip(),
        event_type=(event_type or "Community Event").strip(),
        event_date=event_date,
        start_time=start_time,
        end_time=end_time,
        guest_count=guest_count,
        contact_name=contact_name.strip(),
        contact_phone=contact_phone.strip(),
        contact_email=contact_email.strip().lower(),
        special_requirements=(special_requirements or "").strip(),
        rental_amount=breakdown["rental_amount"],
        additional_charges=breakdown["additional_charges"],
        cleaning_fee=breakdown["cleaning_fee"],
        equipment_fee=breakdown["equipment_fee"],
        tax_amount=breakdown["tax_amount"],
        deposit_amount=breakdown["deposit_amount"],
        total_amount=breakdown["total_amount"],
        status=Booking.Status.PENDING,
        payment_status=Booking.PaymentStatus.UNPAID,
    )

    notify_customer(
        customer=customer,
        title=f"Booking Request Submitted ({booking.reference})",
        message=(
            f"Your booking for {hall.name} on {event_date.isoformat()} "
            f"({start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')}) has been created. "
            f"Total: ₹{booking.total_amount}."
        ),
        notif_type="booking",
    )
    return {
        "waitlisted": False,
        "booking": booking,
    }


@transaction.atomic
def cancel_booking_atomic(booking: Booking, actor, reason: str = "") -> Booking:
    booking = Booking.objects.select_for_update().get(pk=booking.pk)
    if booking.status in [Booking.Status.CANCELLED, Booking.Status.COMPLETED, Booking.Status.REJECTED]:
        raise ValidationError(f"Booking in '{booking.status}' state cannot be cancelled.")

    booking.status = Booking.Status.CANCELLED
    if reason:
        booking.admin_notes = f"{booking.admin_notes}\nCancelled: {reason}".strip()
    if booking.payment_status == Booking.PaymentStatus.PAID:
        booking.payment_status = Booking.PaymentStatus.REFUNDED
    booking.save()

    notify_customer(
        customer=booking.customer,
        title=f"Booking Cancelled ({booking.reference})",
        message=f"Booking {booking.reference} for {booking.hall.name} on {booking.event_date.isoformat()} has been cancelled.",
        notif_type="booking",
    )

    eligible = (
        Waitlist.objects.select_for_update()
        .filter(
            hall=booking.hall,
            requested_date=booking.event_date,
            status=Waitlist.Status.WAITING,
            start_time__lt=booking.end_time,
            end_time__gt=booking.start_time,
        )
        .order_by("position", "created_at")
        .first()
    )
    if eligible:
        eligible.status = Waitlist.Status.NOTIFIED
        eligible.notified_at = timezone.now()
        eligible.save(update_fields=["status", "notified_at"])
        notify_customer(
            customer=eligible.customer,
            title=f"Waitlist Slot Open: {booking.hall.name}",
            message=(
                f"A slot opened on {booking.event_date.isoformat()} "
                f"({booking.start_time.strftime('%H:%M')} - {booking.end_time.strftime('%H:%M')}) "
                f"for {booking.hall.name}. Complete your booking soon to claim it."
            ),
            notif_type="waitlist",
        )

    return booking
