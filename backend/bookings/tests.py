from datetime import date, time, timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from halls.models import Hall
from bookings.models import Booking
from bookings.services import create_booking_atomic, cancel_booking_atomic
from payments.services import create_payment_order, verify_payment_order
from waitlists.models import Waitlist
from invitations.models import Invitation

User = get_user_model()

@override_settings(DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}})
class BookMyHallWorkflowTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            email="cust1@example.com",
            password="StrongPassword123!",
            full_name="Test Customer",
            phone_number="+91 90000 00001",
            role="customer",
        )
        self.admin = User.objects.create_superuser(
            email="admin1@example.com",
            password="AdminPassword123!",
            full_name="Admin User",
            role="admin",
        )
        self.hall = Hall.objects.create(
            name="Civic Auditorium",
            location="Indiranagar",
            address="100 Main Rd",
            city="Bengaluru",
            capacity=200,
            hourly_price=Decimal("4000.00"),
            min_booking_hours=2,
            opening_time=time(8, 0),
            closing_time=time(22, 0),
            facilities=["AC", "Stage", "Sound System"],
            eco_score=90,
        )
        self.future_date = date.today() + timedelta(days=10)
        self.client = APIClient()

    def test_booking_creation_pricing_and_overlap_prevention(self):
        b1 = create_booking_atomic(
            customer=self.customer,
            hall_id=self.hall.id,
            event_name="Annual Meet",
            event_type="Conference",
            event_date=self.future_date,
            start_time=time(10, 0),
            end_time=time(13, 0),
            guest_count=120,
            contact_name="Test Customer",
            contact_phone="+91 90000 00001",
            contact_email="cust1@example.com",
        )
        # 3 hours * 4000 = 12000 rental; + 1500 cleaning = 13500; + 18% tax (2430) = 15930; + 20% deposit (2400) = 18330
        self.assertEqual(b1.rental_amount, Decimal("12000.00"))
        self.assertEqual(b1.total_amount, Decimal("18330.00"))

        with self.assertRaises(ValidationError):
            create_booking_atomic(
                customer=self.customer,
                hall_id=self.hall.id,
                event_name="Overlapping Meet",
                event_type="Workshop",
                event_date=self.future_date,
                start_time=time(12, 0),
                end_time=time(14, 0),
                guest_count=80,
                contact_name="Test Customer",
                contact_phone="+91 90000 00001",
                contact_email="cust1@example.com",
            )

    def test_payment_verification_confirms_booking(self):
        b = create_booking_atomic(
            customer=self.customer,
            hall_id=self.hall.id,
            event_name="Community Gala",
            event_type="Celebration",
            event_date=self.future_date,
            start_time=time(14, 0),
            end_time=time(17, 0),
            guest_count=100,
            contact_name="Test Customer",
            contact_phone="+91 90000 00001",
            contact_email="cust1@example.com",
        )
        order = create_payment_order(booking_id=b.id, user=self.customer, method="demo_upi")
        payment = verify_payment_order(transaction_ref=order["transaction_ref"], user=self.customer)
        b.refresh_from_db()
        self.assertEqual(payment.status, "succeeded")
        self.assertEqual(b.payment_status, "paid")
        self.assertEqual(b.status, "confirmed")

    def test_cancellation_notifies_waitlist(self):
        b = create_booking_atomic(
            customer=self.customer,
            hall_id=self.hall.id,
            event_name="Townhall",
            event_type="Meeting",
            event_date=self.future_date,
            start_time=time(9, 0),
            end_time=time(12, 0),
            guest_count=90,
            contact_name="Test Customer",
            contact_phone="+91 90000 00001",
            contact_email="cust1@example.com",
        )
        other = User.objects.create_user(
            email="cust2@example.com",
            password="StrongPassword123!",
            full_name="Waitlist Customer",
            role="customer",
        )
        w = Waitlist.objects.create(
            customer=other,
            hall=self.hall,
            requested_date=self.future_date,
            start_time=time(10, 0),
            end_time=time(12, 0),
            position=1,
        )
        cancel_booking_atomic(b, self.customer, reason="Schedule change")
        w.refresh_from_db()
        self.assertEqual(w.status, "notified")

    def test_qr_endpoint_returns_png(self):
        b = create_booking_atomic(
            customer=self.customer,
            hall_id=self.hall.id,
            event_name="Art Show",
            event_type="Exhibition",
            event_date=self.future_date,
            start_time=time(16, 0),
            end_time=time(19, 0),
            guest_count=110,
            contact_name="Test Customer",
            contact_phone="+91 90000 00001",
            contact_email="cust1@example.com",
        )
        b.status = Booking.Status.CONFIRMED
        b.save()
        inv = Invitation.objects.create(
            booking=b,
            event_title="Art Show",
            event_date=b.event_date,
            start_time=b.start_time,
            end_time=b.end_time,
            location_text="Civic Auditorium",
            organizer_name="Test Customer",
        )
        res = self.client.get(f"/api/invitations/{inv.code}/qr/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Type"], "image/png")
        self.assertTrue(res.content.startswith(b"\x89PNG"))
