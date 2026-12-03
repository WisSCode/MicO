"""Permisos por rol. La titularidad de cada objeto se resuelve filtrando los querysets."""

from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.common.models import ApprovalStatus


class _HasRole(BasePermission):
    role: str

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and getattr(user, "role", None) == self.role)


class IsCustomer(_HasRole):
    role = Role.CUSTOMER
    message = "Solo disponible para clientes."


class IsMerchant(_HasRole):
    role = Role.MERCHANT
    message = "Solo disponible para comercios."


class IsCourier(_HasRole):
    role = Role.COURIER
    message = "Solo disponible para repartidores."

    def has_permission(self, request: Request, view: APIView) -> bool:
        return super().has_permission(request, view) and hasattr(request.user, "courier_profile")


class IsApprovedCourier(IsCourier):
    message = "Tu cuenta de repartidor aún no está aprobada."

    def has_permission(self, request: Request, view: APIView) -> bool:
        if not super().has_permission(request, view):
            return False
        profile = getattr(request.user, "courier_profile", None)
        return getattr(profile, "approval_status", None) == ApprovalStatus.APPROVED
