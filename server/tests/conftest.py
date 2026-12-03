import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.models import User


@pytest.fixture(autouse=True)
def _clear_cache() -> None:
    cache.clear()  # reinicia los contadores de throttling entre pruebas


@pytest.fixture
def client_for():
    """Cliente de API autenticado como el usuario indicado (anónimo si no se pasa ninguno)."""

    def make(user: User | None = None) -> APIClient:
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    return make
