"""Synthetic vectors only. Never contact the host model during CI."""

import httpx
import pytest

from app.semantic import compare


def test_terms_only_and_normalization(monkeypatch):
    def fake(url, **kw):
        assert url == "http://host.docker.internal:11434/api/embed"
        assert not kw["trust_env"] and not kw["follow_redirects"]
        assert kw["json"] == {
            "model": "test",
            "input": ["TensorFlow", "Python", "PyTorch"],
            "truncate": False,
        }
        return httpx.Response(
            200, request=httpx.Request("POST", url), json={"embeddings": [[3, 0], [0, 2], [4, 3]]}
        )

    monkeypatch.setattr(httpx, "post", fake)
    output = compare(
        "Private Person private@example.invalid\nPython, PyTorch\nNo experience with AWS",
        ["TensorFlow", "untrusted text"],
        "test",
    )
    assert output == {
        "status": "compared",
        "links": [{"experience": "PyTorch", "gap": "TensorFlow", "similarity": 0.8}],
    }


@pytest.mark.parametrize(
    "rows",
    [
        None,
        [],
        [[1, 1]],
        [[1, 0], [1]],
        [[0, 0], [1, 0]],
        [[True, 0], [1, 0]],
        [[1, 2], [1, 2, 3]],
        [[1, 0], ["bad", 1]],
    ],
)
def test_unavailable_vectors(monkeypatch, rows):
    monkeypatch.setattr(
        httpx,
        "post",
        lambda url, **kw: httpx.Response(
            200, request=httpx.Request("POST", url), json={"embeddings": rows}
        ),
    )
    assert compare("PyTorch", ["TensorFlow"], "test") == {"status": "unavailable"}


def test_fallback(monkeypatch):
    def timeout(*args, **kw):
        raise httpx.ReadTimeout("mocked")

    monkeypatch.setattr(httpx, "post", timeout)
    assert compare("Python", ["SQL"], "test")["status"] == "unavailable"
    assert compare("Python", ["SQL"], "")["status"] == "unconfigured"
    assert compare("Python", [], "test")["status"] == "insufficient"
