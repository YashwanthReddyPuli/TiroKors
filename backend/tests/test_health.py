from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.api.v1 import health as health_module
from app.main import app

client = TestClient(app)


def test_live_without_db():
    for path in ("/health", "/api/v1/health"):
        response = client.get(path)
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


def test_database_ready(monkeypatch):
    monkeypatch.setattr(health_module, "ping_database", lambda: None)
    for path in ("/ready", "/api/v1/ready"):
        response = client.get(path)
        assert response.status_code == 200
        assert response.json()["database"] == "reachable"


def test_database_offline_does_not_leak_details(monkeypatch):
    def fail():
        raise OperationalError("SELECT 1", {}, RuntimeError("sensitive database details"))

    monkeypatch.setattr(health_module, "ping_database", fail)
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "database": "unavailable"}
    assert "sensitive" not in response.text


def test_status_is_honest():
    response = client.get("/api/v1/status")
    assert response.status_code == 200
    assert response.json()["version"] == "1.0.0"
    assert response.json()["stage"] == "stable"
