import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_endpoint_reports_ok() -> None:
    response = APIClient().get("/api/v1/health/")

    assert response.status_code == 200
    body = response.json()
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["postgis"]
