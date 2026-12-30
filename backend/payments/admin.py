from django.contrib import admin
from .models import Payment

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("transaction_ref", "booking", "amount", "method", "status", "is_demo", "paid_at", "created_at")
    list_filter = ("status", "method", "is_demo", "created_at")
    search_fields = ("transaction_ref", "booking__reference", "gateway_order_id", "gateway_payment_id")
