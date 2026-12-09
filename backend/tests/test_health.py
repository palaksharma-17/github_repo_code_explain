"""Tests for application health and status endpoints."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_check_returns_200() -> None:
    """GET /health must return HTTP 200 with service status ok."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "github-code-explainer",
    }


def test_readiness_check_returns_200() -> None:
    """GET /health/ready reports config and storage writability without exposing secrets."""
    response = client.get("/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["service"] == "github-code-explainer"
    assert "anthropic_configured" in body
    assert "chroma_path_writable" in body
    assert body["chroma_path_writable"] is True
