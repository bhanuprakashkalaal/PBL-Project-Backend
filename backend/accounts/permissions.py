from rest_framework.permissions import BasePermission

class IsAdminRole(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_admin_user)

class IsOwnerOrAdmin(BasePermission):
    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_admin_user:
            return True
        owner = getattr(obj, "customer", None) or getattr(obj, "user", None)
        if owner is None and hasattr(obj, "booking"):
            owner = getattr(obj.booking, "customer", None)
        return owner == request.user
