"""Provider-selection API defaults.

Regression: omitting "model" used to fall back to ACTIVE_AI_PROVIDER (a
provider *name*), so selecting Ollama directly failed with
"Model ollama is not installed locally". The API must fall back to the
selected provider's own configured default model.
"""
from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path

os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.gettempdir()}/aiguard_psel_{uuid.uuid4().hex[:8]}.db")
os.environ["AIGUARD_ENV"] = "test"
os.environ["ALLOW_DEMO_LOGIN"] = "true"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.api import providers as providers_api  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.main import app  # noqa: E402

API = "/api/v1"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_select_defaults_to_selected_provider_model(client, monkeypatch):
    r = client.post(f"{API}/auth/demo-login", json={"role": "admin"})
    assert r.status_code == 200, r.text
    token = r.json().get("token") or r.json().get("access_token")

    captured = {}

    def fake_select(db, *, organization_id, provider, model, selected_by=None):
        captured.update(provider=provider, model=model, organization_id=organization_id)
        return type("Row", (), {"provider": provider, "model": model})()

    # select_provider is imported inside the endpoint, so patch the source module.
    import app.provider_manager as pm
    monkeypatch.setattr(pm, "select_provider", fake_select)

    resp = client.put(
        f"{API}/providers/select",
        json={"provider": "ollama"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200, resp.text
    assert captured["provider"] == "ollama"
    assert captured["model"] == settings.ollama_model
    assert captured["model"] != "ollama" or settings.ollama_model == "ollama"


def test_select_explicit_model_is_preserved(client, monkeypatch):
    r = client.post(f"{API}/auth/demo-login", json={"role": "admin"})
    token = r.json().get("token") or r.json().get("access_token")
    captured = {}

    def fake_select(db, *, organization_id, provider, model, selected_by=None):
        captured["model"] = model
        return type("Row", (), {"provider": provider, "model": model})()

    import app.provider_manager as pm
    monkeypatch.setattr(pm, "select_provider", fake_select)
    resp = client.put(
        f"{API}/providers/select",
        json={"provider": "ollama", "model": "custom-model:7b"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200, resp.text
    assert captured["model"] == "custom-model:7b"
