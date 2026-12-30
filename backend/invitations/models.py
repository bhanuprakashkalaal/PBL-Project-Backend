import uuid
from django.db import models
from bookings.models import Booking

class Invitation(models.Model):
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="invitation")
    code = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)
    event_title = models.CharField(max_length=200)
    event_description = models.TextField(blank=True)
    event_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    location_text = models.CharField(max_length=255)
    organizer_name = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Invitation {self.code} - {self.event_title}"
