from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import Notification
from .serializers import NotificationSerializer

class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Notification.objects.filter(customer=self.request.user)
        unread = self.request.query_params.get("unread")
        if unread in ("true", "1"):
            qs = qs.filter(is_read=False)
        return qs

    def list(self, request, *args, **kwargs):
        qs = self.get_queryset()
        unread_count = Notification.objects.filter(customer=request.user, is_read=False).count()
        page = self.paginate_queryset(qs)
        if page is not None:
            ser = self.get_serializer(page, many=True)
            resp = self.get_paginated_response(ser.data)
            resp.data["unread_count"] = unread_count
            return resp
        ser = self.get_serializer(qs, many=True)
        return Response({"unread_count": unread_count, "results": ser.data})

    @action(detail=True, methods=["post"], url_path="read")
    def mark_read(self, request, pk=None):
        notif = self.get_object()
        notif.is_read = True
        notif.save(update_fields=["is_read"])
        return Response({"id": notif.id, "is_read": True})

    @action(detail=False, methods=["post"], url_path="read-all")
    def mark_all_read(self, request):
        Notification.objects.filter(customer=request.user, is_read=False).update(is_read=True)
        return Response({"detail": "All notifications marked as read."})
