from django.contrib import admin
from .models import Hall, HallAvailability

@admin.register(Hall)
class HallAdmin(admin.ModelAdmin):
    list_display = ("name", "location", "city", "capacity", "hourly_price", "min_booking_hours", "eco_score", "is_active")
    list_filter = ("is_active", "city", "location")
    search_fields = ("name", "location", "address", "description")

@admin.register(HallAvailability)
class HallAvailabilityAdmin(admin.ModelAdmin):
    list_display = ("hall", "date", "start_time", "end_time", "status", "block_reason")
    list_filter = ("status", "date", "hall")
    search_fields = ("hall__name", "block_reason")
