from typing import cast

from rest_framework.request import Request

from apps.accounts.models import User


def current_user(request: Request) -> User:
    """Usuario autenticado de la petición (los permisos ya garantizan que lo está)."""
    return cast(User, request.user)
