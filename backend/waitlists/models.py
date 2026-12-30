from django.conf import settings
from django.db import models
from halls.models import Hall

class Waitlist(models.Model):
    class Status(models.TextChoices):
        WAITING = "waiting", "Waiting"
        NOTIFIED = "notified", "Notified"
        BOOKED = "booked", "Booked"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"

    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="waitlist_entries")
    hall = models.ForeignKey(Hall, on_delete=models.CASCADE, related_name="waitlist_entries")
    requested_date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    position = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.WAITING, db_index=True)
    notified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["requested_date", "position", "created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "hall", "requested_date", "start_time", "end_time"],
                condition=models.Q(status__in=["waiting", "notified"]),
                name="unique_active_waitlist_per_customer_slot",
            )
        ]

    def __str__(self):
        return f"#{self.position} {self.customer.email} - {self.hall.name} ({self.requested_date})"
