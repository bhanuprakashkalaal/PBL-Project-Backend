from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from bookings.models import Booking
from halls.models import Hall

class Review(models.Model):
    class ModerationStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="review")
    hall = models.ForeignKey(Hall, on_delete=models.CASCADE, related_name="reviews")
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField()
    moderation_status = models.CharField(max_length=20, choices=ModerationStatus.choices, default=ModerationStatus.PENDING, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["hall", "moderation_status"])]

    def __str__(self):
        return f"{self.hall.name} - {self.rating}/5 by {self.customer.email} [{self.moderation_status}]"
