from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth import get_user_model

User = get_user_model()

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("email", "full_name", "phone_number", "role", "is_active", "created_at")
    list_filter = ("role", "is_active", "created_at")
    search_fields = ("email", "full_name", "phone_number")
    ordering = ("-created_at",)
    fieldsets = BaseUserAdmin.fieldsets + (
        ("BookMyHall Profile", {"fields": ("full_name", "phone_number", "role")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("BookMyHall Profile", {"fields": ("email", "full_name", "phone_number", "role")}),
    )
