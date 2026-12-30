from datetime import time
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from PIL import Image

def validate_hall_image(image_file):
    if not image_file:
        return
    if image_file.size > getattr(settings, "MAX_IMAGE_UPLOAD_BYTES", 5 * 1024 * 1024):
        raise ValidationError("Image file size must not exceed 5 MB.")
    try:
        image_file.seek(0)
        with Image.open(image_file) as img:
            img.verify()
            fmt = (img.format or "").upper()
        image_file.seek(0)
        allowed = getattr(settings, "ALLOWED_IMAGE_FORMATS", {"JPEG", "PNG", "WEBP"})
        if fmt not in allowed:
            raise ValidationError(f"Unsupported image format '{fmt}'. Allowed formats: {', '.join(sorted(allowed))}.")
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError("Uploaded file is not a valid image.") from exc

class Hall(models.Model):
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    location = models.CharField(max_length=150, db_index=True)
    address = models.CharField(max_length=300, blank=True)
    city = models.CharField(max_length=120, default="Bengaluru", db_index=True)
    capacity = models.PositiveIntegerField(validators=[MinValueValidator(1)], db_index=True)
    hourly_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)], db_index=True)
    min_booking_hours = models.PositiveIntegerField(default=2, validators=[MinValueValidator(1), MaxValueValidator(24)])
    opening_time = models.TimeField(default=time(7, 0))
    closing_time = models.TimeField(default=time(23, 0))
    facilities = models.JSONField(default=list, blank=True)
    accessibility_info = models.TextField(blank=True)
    sustainability_info = models.TextField(blank=True)
    eco_score = models.PositiveSmallIntegerField(default=80, validators=[MinValueValidator(0), MaxValueValidator(100)])
    image = models.ImageField(upload_to="halls/", blank=True, null=True, validators=[validate_hall_image])
    image_url_fallback = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["is_active", "city", "location"]),
            models.Index(fields=["is_active", "hourly_price"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.location})"

class HallAvailability(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "available", "Available"
        BLOCKED = "blocked", "Blocked"
        MAINTENANCE = "maintenance", "Maintenance"

    hall = models.ForeignKey(Hall, on_delete=models.CASCADE, related_name="availability_slots")
    date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.BLOCKED)
    block_reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date", "start_time"]
        indexes = [
            models.Index(fields=["hall", "date", "status"]),
        ]

    def clean(self):
        if self.end_time <= self.start_time:
            raise ValidationError("End time must be after start time.")

    def __str__(self):
        return f"{self.hall.name} on {self.date} ({self.start_time}-{self.end_time}) [{self.status}]"
