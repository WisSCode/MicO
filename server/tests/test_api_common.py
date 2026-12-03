import json

import pytest
from django.db import IntegrityError
from django.test import RequestFactory

from apps.common.problems import problem_exception_handler, server_error
from config.observability import init_sentry

pytestmark = pytest.mark.django_db


def test_unknown_route_returns_problem_json(client):
    response = client.get("/api/v1/no-existe/")

    assert response.status_code == 404
    assert response["Content-Type"] == "application/problem+json"
    assert response.json()["code"] == "not_found"


def test_unexpected_errors_do_not_leak_details():
    assert problem_exception_handler(RuntimeError("secreto interno"), {}) is None

    response = server_error(RequestFactory().get("/"))

    assert response.status_code == 500
    assert json.loads(response.content)["code"] == "server_error"
    assert b"secreto" not in response.content


def test_integrity_errors_become_conflicts_without_sql():
    response = problem_exception_handler(IntegrityError("duplicate key en tabla x"), {})

    assert response is not None
    assert response.status_code == 409
    assert "tabla" not in str(response.data)


def test_request_id_is_returned_and_sanitized(client):
    valid = client.get("/api/v1/health/", headers={"X-Request-ID": "abc12345-xyz"})
    invalid = client.get("/api/v1/health/", headers={"X-Request-ID": "<script>"})

    assert valid["X-Request-ID"] == "abc12345-xyz"
    assert invalid["X-Request-ID"] != "<script>"


def test_sentry_only_starts_with_a_dsn(monkeypatch):
    calls: list[dict[str, object]] = []
    monkeypatch.setattr("sentry_sdk.init", lambda **kwargs: calls.append(kwargs))

    init_sentry(dsn="", environment="test", traces_sample_rate=0)
    init_sentry(dsn="https://k@example.invalid/1", environment="test", traces_sample_rate=0)

    assert len(calls) == 1
    assert calls[0]["data_collection"]["user_info"] is False  # type: ignore[index]
