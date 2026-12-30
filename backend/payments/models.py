import uuid
from django.conf import settings
from django.db import models
from bookings.models import Booking

def generate_txn_ref():
    return f"TXN-{uuid.uuid4().hex[:10].upper()}"

class Payment(models.Model):
    class Method(models.TextChoices):
        DEMO_UPI = "demo_upi", "Demo UPI (Simulation)"
        DEMO_CARD = "demo_card", "Demo Card (Simulation)"
        CASH = "cash", "Cash / Counter Demo"
        RAZORPAY = "razorpay", "Razorpay Online"

    class Status(models.TextChoices):
        INITIATED = "initiated", "Initiated"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"

    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="payments")
    transaction_ref = models.CharField(max_length=40, unique=True, default=generate_txn_ref, db_index=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    method = models.CharField(max_length=20, choices=Method.choices, default=Method.DEMO_UPI)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.INITIATED, db_index=True)
    gateway_order_id = models.CharField(max_length=120, blank=True)
    gateway_payment_id = models.CharField(max_length=120, blank=True)
    failure_reason = models.CharField(max_length=255, blank=True)
    is_demo = models.BooleanField(default=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.transaction_ref} ({self.status}) - ₹{self.amount}"
