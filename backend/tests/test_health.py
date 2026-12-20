import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.config import Settings


def test_root_endpoint(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "MIDKNIGHT CIPHER API"
    assert body["health"] == "/api/v1/health"
    assert "x-request-id" in response.headers


def test_health_ok_when_database_reachable(client: TestClient, fake_db) -> None:
    fake_db.execute.return_value.first.return_value = ("0002_full_48_table_schema",)
    fake_db.execute.return_value.scalar.return_value = 48

    response = client.get("/api/v1/health", headers={"X-Request-ID": "trace-abc-123"})

    assert response.status_code == 200
    assert response.headers["x-request-id"] == "trace-abc-123"
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"]["status"] == "up"
    assert isinstance(body["database"]["latency_ms"], float)
    assert body["database"]["alembic_revision"] == "0002_full_48_table_schema"
    assert body["database"]["table_count"] == 48
    assert body["default_currency"] == "INR"


def test_health_degraded_when_database_unavailable(client: TestClient, fake_db) -> None:
    fake_db.execute.side_effect = OperationalError("SELECT 1", {}, Exception("conn refused"))

    response = client.get("/api/v1/health")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"]["status"] == "down"
    assert body["database"]["latency_ms"] is None


def test_not_found_returns_standard_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "not_found"
    assert "message" in body["error"]
    assert body["request_id"] == response.headers["x-request-id"]


def test_settings_rejects_invalid_currency() -> None:
    with pytest.raises(ValueError, match="3-letter ISO-4217"):
        Settings(default_currency="RUPEES")


def test_settings_rejects_invalid_environment() -> None:
    with pytest.raises(ValueError, match="environment must be one of"):
        Settings(environment="invalid")
