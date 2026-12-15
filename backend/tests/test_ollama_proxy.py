"""Tests for the authenticated local Ollama proxy and OllamaProvider auth headers."""
from __future__ import annotations

from pathlib import Path
import sys

import httpx
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from deploy.ollama_proxy import create_proxy_app  # noqa: E402


def _mock_transport(handler):
    return httpx.MockTransport(handler)


def test_proxy_requires_non_empty_token():
    with pytest.raises(RuntimeError):
        create_proxy_app(token="")


def test_proxy_health_has_no_secrets():
    app = create_proxy_app(token="secret-token-123")
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"ok": True, "service": "aiguard-ollama-proxy"}


def test_proxy_rejects_missing_and_invalid_auth():
    app = create_proxy_app(token="secret-token-123")
    client = TestClient(app)

    assert client.get("/api/tags").status_code == 401
    assert client.get("/api/tags", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.post("/api/chat", json={"model": "qwen3.5:4b"}).status_code == 401
    assert client.get("/api/tags", headers={"Authorization": "Basic abc"}).status_code == 401


def test_proxy_allows_tags_and_chat_with_valid_auth():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path))
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen3.5:4b"}]})
        return httpx.Response(200, json={"message": {"content": "OK"}})

    app = create_proxy_app(token="secret-token-123", transport=_mock_transport(handler))
    client = TestClient(app)
    auth = {"Authorization": "Bearer secret-token-123"}

    tags = client.get("/api/tags", headers=auth)
    assert tags.status_code == 200
    assert tags.json()["models"][0]["name"] == "qwen3.5:4b"

    chat = client.post("/api/chat", headers=auth, json={"model": "qwen3.5:4b", "messages": []})
    assert chat.status_code == 200
    assert chat.json()["message"]["content"] == "OK"
    assert seen == [("GET", "/api/tags"), ("POST", "/api/chat")]


def test_proxy_blocks_disallowed_routes_and_methods():
    app = create_proxy_app(token="secret-token-123")
    client = TestClient(app)
    auth = {"Authorization": "Bearer secret-token-123"}

    for method, path in [
        ("POST", "/api/pull"),
        ("DELETE", "/api/delete"),
        ("POST", "/api/create"),
        ("POST", "/api/copy"),
        ("POST", "/api/push"),
        ("POST", "/api/tags"),
        ("GET", "/api/chat"),
    ]:
        resp = client.request(method, path, headers=auth)
        assert resp.status_code == 403, f"Expected 403 for {method} {path}, got {resp.status_code}"


def test_proxy_enforces_payload_size_limit():
    app = create_proxy_app(token="secret-token-123", max_bytes=32)
    client = TestClient(app)
    resp = client.post(
        "/api/chat",
        headers={"Authorization": "Bearer secret-token-123"},
        content=b"x" * 64,
    )
    assert resp.status_code == 413


def test_proxy_handles_upstream_timeout_and_connect_error():
    def timeout_handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    app_timeout = create_proxy_app(token="secret-token-123", transport=_mock_transport(timeout_handler))
    assert TestClient(app_timeout).get("/api/tags", headers={"Authorization": "Bearer secret-token-123"}).status_code == 504

    def connect_handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    app_down = create_proxy_app(token="secret-token-123", transport=_mock_transport(connect_handler))
    assert TestClient(app_down).get("/api/tags", headers={"Authorization": "Bearer secret-token-123"}).status_code == 502


def test_ollama_provider_sends_bearer_token(monkeypatch):
    from dataclasses import replace
    from app.provider_manager import OllamaProvider, settings as pm_settings

    patched = replace(pm_settings, ollama_base_url="https://ollama.example.com", ollama_auth_token="tok-xyz", ollama_model="qwen3.5:4b")
    monkeypatch.setattr("app.provider_manager.settings", patched)
    captured = []

    def fake_get(url, headers=None, timeout=None):
        captured.append(("GET", url, headers))
        return httpx.Response(200, json={"models": [{"name": "qwen3.5:4b"}]})

    def fake_post(url, json=None, headers=None, timeout=None):
        captured.append(("POST", url, headers))
        return httpx.Response(200, json={"message": {"content": "OK"}, "prompt_eval_count": 5, "eval_count": 2})

    monkeypatch.setattr("app.provider_manager.httpx.get", fake_get)
    monkeypatch.setattr("app.provider_manager.httpx.post", fake_post)

    OllamaProvider._probe_cache.clear()
    health = OllamaProvider().health_check("qwen3.5:4b")
    assert health["ok"] is True
    assert captured[0] == ("GET", "https://ollama.example.com/api/tags", {"Authorization": "Bearer tok-xyz"})
    assert captured[1] == ("POST", "https://ollama.example.com/api/chat", {"Authorization": "Bearer tok-xyz"})
