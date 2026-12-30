from django.contrib import admin
from .models import Booking

@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("reference", "hall", "customer", "event_date", "start_time", "end_time", "total_amount", "status", "payment_status")
    list_filter = ("status", "payment_status", "event_date", "hall")
    search_fields = ("reference", "event_name", "contact_name", "contact_email", "customer__email")
