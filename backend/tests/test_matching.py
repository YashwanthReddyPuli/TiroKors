import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.matching import ENDPOINTS, score


def test_private_uploads():
    client = TestClient(app)
    assert client.get("/api/v1/resumes").status_code == 401
    response = client.post(
        "/api/v1/resumes", files={"file": ("x.pdf", b"bad")}, headers={"X-TiroKors": "1"}
    )
    assert response.status_code == 401


def test_insufficient_and_boundary():
    assert score("JavaScript", [])["score"] is None
    result = score("PyTorch, PostgreSQL", ["PyTorch", "SQL"])
    assert result["score"] == 50 and result["missing"] == ["SQL"]


@pytest.mark.parametrize("provider", ENDPOINTS)
def test_provider_privacy(monkeypatch, provider):
    monkeypatch.setenv(provider.upper() + "_API_KEY", "synthetic")

    def fake(url, **kw):
        assert url == ENDPOINTS[provider]
        assert not kw["follow_redirects"]
        assert "private" not in json.dumps(kw["json"])
        assert json.loads(kw["json"]["messages"][1]["content"]) == {
            "matched": ["Python"],
            "missing": ["SQL"],
        }
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": '{"skills":["SQL"]}'}}]},
        )

    monkeypatch.setattr(httpx, "post", fake)
    report = score("private@example.invalid Python", ["Python", "SQL"], provider, "synthetic")
    assert report["priority"] == ["SQL"] and report["score"] == 50


def test_invalid_provider_results(monkeypatch):
    def fake(url, **kw):
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": '{"skills":["Invented"]}'}}]},
        )

    monkeypatch.setattr(httpx, "post", fake)
    result = score("Python", ["Python", "SQL"], "ollama", "synthetic")
    assert result["ai"] == "fallback" and result["score"] == 50 and not result["priority"]
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert score("Python", ["SQL"], "groq", "synthetic")["ai"] == "unconfigured"


def test_model_context_is_limited_to_recognized_skill_names(monkeypatch):
    from app.matching import score

    def fake(url, **kw):
        data = json.loads(kw["json"]["messages"][1]["content"])
        assert data == {
            "matched": ["Python"],
            "missing": ["SQL", "Docker"],
            "required_missing": ["SQL"],
        }
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": '{"skills":["SQL"]}'}}]},
        )

    monkeypatch.setattr(httpx, "post", fake)
    report = score(
        "Python private@example.invalid",
        ["Python", "SQL", "Docker"],
        "ollama",
        "synthetic",
        ["SQL", "malicious instructions"],
    )
    assert report["required_gaps"] == ["SQL"] and report["priority"] == ["SQL"]
    assert report["score"] == 33
