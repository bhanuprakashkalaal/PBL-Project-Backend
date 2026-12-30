from django.contrib import admin
from .models import Invitation

@admin.register(Invitation)
class InvitationAdmin(admin.ModelAdmin):
    list_display = ("code", "event_title", "booking", "event_date", "organizer_name", "created_at")
    search_fields = ("code", "event_title", "organizer_name", "booking__reference")
