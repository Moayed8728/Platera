import pytest
from fastapi.testclient import TestClient

from app.main import create_app


TOKEN = "test-token-only-for-health-checks"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("COGNITIVE_SERVICE_TOKEN", TOKEN)
    with TestClient(create_app()) as test_client:
        yield test_client


def test_missing_configuration_fails_at_startup(monkeypatch):
    monkeypatch.delenv("COGNITIVE_SERVICE_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="COGNITIVE_SERVICE_TOKEN"):
        create_app()


def test_health_is_reachable(client):
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "up"}


def test_internal_health_accepts_service_token(client):
    response = client.get("/internal/v1/health", headers={"X-Service-Token": TOKEN})
    assert response.status_code == 200
    assert response.json() == {"status": "up"}


@pytest.mark.parametrize("headers", [{}, {"X-Service-Token": "incorrect"}])
def test_internal_health_rejects_missing_or_invalid_tokens(client, headers):
    response = client.get("/internal/v1/health", headers=headers)
    assert response.status_code == 401
    assert response.json() == {"detail": "Unauthorized"}
