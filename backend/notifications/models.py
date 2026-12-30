from django.conf import settings
from django.db import models

class Notification(models.Model):
    class NotifType(models.TextChoices):
        BOOKING = "booking", "Booking"
        PAYMENT = "payment", "Payment"
        WAITLIST = "waitlist", "Waitlist"
        INVITATION = "invitation", "Invitation"
        REVIEW = "review", "Review"
        SYSTEM = "system", "System"

    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=200)
    message = models.TextField()
    notif_type = models.CharField(max_length=20, choices=NotifType.choices, default=NotifType.SYSTEM)
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["customer", "is_read", "-created_at"])]

    def __str__(self):
        return f"[{self.notif_type}] {self.title} -> {self.customer.email}"

def notify_customer(customer, title: str, message: str, notif_type: str = Notification.NotifType.SYSTEM):
    return Notification.objects.create(
        customer=customer,
        title=title,
        message=message,
        notif_type=notif_type,
    )
