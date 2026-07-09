"""Tests for the main entrypoint and health routes."""

from core.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_health() -> None:
    """Verifies that the /health endpoint responds successfully."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
