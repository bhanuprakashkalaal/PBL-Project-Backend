from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import path, include
from accounts.admin_views import (
    AdminOverviewView,
    AdminBookingDecisionView,
    AdminReviewModerateView,
    AdminCustomerListView,
    AdminCustomerToggleActiveView,
    AdminWaitlistNotifyView,
)

def health_check(request):
    return JsonResponse({"status": "ok", "service": "BookMyHall API"})

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="api-health"),
    path("api/accounts/", include("accounts.urls")),
    path("api/halls/", include("halls.urls")),
    path("api/bookings/", include("bookings.urls")),
    path("api/payments/", include("payments.urls")),
    path("api/waitlists/", include("waitlists.urls")),
    path("api/invitations/", include("invitations.urls")),
    path("api/reviews/", include("reviews.urls")),
    path("api/notifications/", include("notifications.urls")),
    path("api/admin/overview/", AdminOverviewView.as_view(), name="admin-overview"),
    path("api/admin/bookings/<int:pk>/decision/", AdminBookingDecisionView.as_view(), name="admin-booking-decision"),
    path("api/admin/reviews/<int:pk>/moderate/", AdminReviewModerateView.as_view(), name="admin-review-moderate"),
    path("api/admin/customers/", AdminCustomerListView.as_view(), name="admin-customers"),
    path("api/admin/customers/<int:pk>/toggle-active/", AdminCustomerToggleActiveView.as_view(), name="admin-customer-toggle"),
    path("api/admin/waitlists/<int:pk>/notify/", AdminWaitlistNotifyView.as_view(), name="admin-waitlist-notify"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
