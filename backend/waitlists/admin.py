from django.contrib import admin
from .models import Waitlist

@admin.register(Waitlist)
class WaitlistAdmin(admin.ModelAdmin):
    list_display = ("position", "hall", "customer", "requested_date", "start_time", "end_time", "status", "notified_at")
    list_filter = ("status", "requested_date", "hall")
    search_fields = ("hall__name", "customer__email")
