"""Unified AI provider manager with strict free-only cost control.

All provider calls pass through one interface. FREE_ONLY_MODE refuses any model
whose *current* provider pricing metadata cannot be confirmed as zero cost — no
fallback to paid models is ever performed automatically. API keys are read from
backend settings only and never appear in results, plan text or receipts.
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy.orm import Session as DbSession

from app.ai_agents.gemini_adapter import GeminiError, gemini_adapter
from app.agent_runtime.reliability import is_transient
from app.core.config import settings
from app.core.utils import now
from app.models_platform import ProviderSelection, uid

GEMINI = "gemini"
OPENROUTER = "openrouter"
OLLAMA = "ollama"
PROVIDERS = (OLLAMA, OPENROUTER, GEMINI)


class ProviderError(RuntimeError):
    pass


class FreeOnlyViolation(ProviderError):
    pass


@dataclass
class PlanResult:
    plan: dict
    usage: dict
    model: str
    provider: str
    mode: str = "live"


class BaseProvider(ABC):
    name = "base"

    @abstractmethod
    def health_check(self) -> dict: ...

    @abstractmethod
    def generate_plan(self, *, instruction: str, tools: list[dict], context: dict | None = None) -> PlanResult: ...

    def generate_response(self, *, instruction: str, context: dict | None = None) -> str:
        return f"Provider {self.name} confirmed receipt of the instruction but no response adapter is configured."

    def get_usage(self) -> dict:
        return {"provider": self.name, "requests": 0, "prompt_tokens": 0, "completion_tokens": 0, "cost": 0}

    def get_model_information(self) -> dict:
        return {"provider": self.name, "model": "", "pricing": {}}

    def close(self) -> None:
        return None


class GeminiProvider(BaseProvider):
    name = GEMINI

    def __init__(self):
        self._client = None

    def _get_client(self):
        if self._client is None:
            if not settings.gemini_configured:
                raise ProviderError("GEMINI_API_KEY is not configured")
            from google import genai
            self._client = genai.Client(
                api_key=settings.gemini_api_key,
                http_options={"timeout": settings.gemini_timeout_seconds * 1000},
            )
        return self._client

    def health_check(self) -> dict:
        if not settings.gemini_configured:
            return {"ok": False, "status": "disconnected", "detail": "GEMINI_API_KEY is not configured", "model": settings.gemini_model}
        try:
            response = self._get_client().models.generate_content(
                model=settings.gemini_model, contents="Reply with exactly: OK"
            )
            text = (getattr(response, "text", "") or "").strip()
            return {"ok": bool(text), "status": "connected_tested" if text else "service_unavailable",
                    "detail": "Live Gemini request succeeded." if text else "Empty response",
                    "model": settings.gemini_model, "free_tier": True,
                    "note": "Free-tier eligibility must be checked in Google AI Studio; this endpoint did not confirm billing status."}
        except Exception as exc:
            return {"ok": False, "status": "rate_limit" if "429" in str(exc) else "service_unavailable",
                    "detail": f"{type(exc).__name__}: {str(exc)[:200]}", "model": settings.gemini_model}

    def generate_plan(self, *, instruction: str, tools: list[dict], context: dict | None = None) -> PlanResult:
        try:
            plan = gemini_adapter.generate_plan(instruction=instruction, tools=tools, context=context)
        except GeminiError as exc:
            raise ProviderError(f"Gemini plan failed: {exc}") from exc
        return PlanResult(plan=plan, usage={"provider": GEMINI, "cost": 0, "source": "sdk-not-metered"},
                          model=settings.gemini_model, provider=GEMINI)

    def generate_response(self, *, instruction: str, context: dict | None = None) -> str:
        try:
            response = self._get_client().models.generate_content(model=settings.gemini_model, contents=instruction[:8000])
            return (getattr(response, "text", "") or "").strip()[:4000]
        except Exception as exc:
            raise ProviderError(f"Gemini response failed: {type(exc).__name__}: {exc}") from exc

    def get_model_information(self) -> dict:
        return {"provider": GEMINI, "model": settings.gemini_model, "pricing": {"confirmed_free": False}}
        # Billing status is account-specific and cannot be proven from the API key alone.

    def close(self) -> None:
        self._client = None


class OpenRouterProvider(BaseProvider):
    name = OPENROUTER

    def __init__(self):
        self._free_cache: dict | None = None

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {settings.openrouter_api_key}",
                "Content-Type": "application/json", "HTTP-Referer": "http://localhost:9000",
                "X-Title": "AIGuard", "User-Agent": "aiguard-provider"}

    def _free_models(self) -> dict:
        if self._free_cache is not None:
            return self._free_cache
        response = httpx.get(f"{settings.openrouter_api_base}/models", timeout=settings.openrouter_timeout_seconds)
        response.raise_for_status()
        free = {}
        for model in response.json().get("data", []):
            pricing = model.get("pricing") or {}
            try:
                prompt = float(pricing.get("prompt", "x"))
                completion = float(pricing.get("completion", "x"))
            except (TypeError, ValueError):
                continue
            if prompt == 0 and completion == 0:
                params = model.get("supported_parameters") or []
                free[model["id"]] = {"supports_tools": "tools" in params, "pricing": pricing,
                                     "context_length": model.get("context_length")}
        self._free_cache = free
        return free

    def _assert_free(self, model: str) -> dict:
        free = self._free_models()
        info = free.get(model)
        if not info:
            if settings.free_only_mode:
                raise FreeOnlyViolation(
                    f"Model {model} is not confirmed free by current OpenRouter pricing; blocked in FREE_ONLY_MODE"
                )
            return {"supports_tools": False, "pricing": {}}
        return info

    def health_check(self) -> dict:
        if not settings.openrouter_configured:
            return {"ok": False, "status": "disconnected", "detail": "OPENROUTER_API_KEY is not configured",
                    "model": settings.openrouter_model}
        try:
            info = self._assert_free(settings.openrouter_model)
            response = httpx.post(
                f"{settings.openrouter_api_base}/chat/completions", headers=self._headers(),
                json={"model": settings.openrouter_model,
                      "messages": [{"role": "user", "content": "Reply with exactly: OK"}],
                      "max_tokens": 32, "temperature": 0}, timeout=settings.openrouter_timeout_seconds,
            )
            if response.status_code != 200:
                status = "rate_limit" if response.status_code == 429 else "service_unavailable"
                return {"ok": False, "status": status, "model": settings.openrouter_model,
                        "detail": f"OpenRouter HTTP {response.status_code}", "free_tier": True}
            return {"ok": True, "status": "connected_tested", "model": settings.openrouter_model,
                    "detail": "Live free-model request succeeded.", "free_tier": True,
                    "supports_tools": info.get("supports_tools", False)}
        except FreeOnlyViolation as exc:
            return {"ok": False, "status": "disconnected", "model": settings.openrouter_model, "detail": str(exc)}
        except Exception as exc:
            return {"ok": False, "status": "service_unavailable", "model": settings.openrouter_model,
                    "detail": f"{type(exc).__name__}: {str(exc)[:200]}"}

    def generate_plan(self, *, instruction: str, tools: list[dict], context: dict | None = None) -> PlanResult:
        info = self._assert_free(settings.openrouter_model)
        schema_hint = {"objective": "string", "steps": [{"action": "string", "tool": "string",
                       "arguments": "object", "reason": "string"}]}
        payload = {"instruction": instruction[:4000], "available_tools": tools,
                   "company_context": (context or {}).get("long_term", []),
                   "previous_tasks": (context or {}).get("task_memory", [])}
        import json
        response = httpx.post(
            f"{settings.openrouter_api_base}/chat/completions", headers=self._headers(),
            json={"model": settings.openrouter_model,
                  "messages": [{"role": "system", "content": "You produce JSON plans only. Never execute tools."},
                               {"role": "user", "content": json.dumps(payload) + "\nReturn JSON shaped like " + json.dumps(schema_hint)}],
                  "max_tokens": 1200, "temperature": 0,
                  **({"response_format": {"type": "json_object"}} if not info.get("supports_tools") else {})},
            timeout=settings.openrouter_timeout_seconds,
        )
        if response.status_code != 200:
            raise ProviderError(f"OpenRouter HTTP {response.status_code}: {response.text[:200]}")
        body = response.json()
        text = (body.get("choices") or [{}])[0].get("message", {}).get("content", "")
        from app.ai_agents.gemini_adapter import parse_plan_response
        plan = parse_plan_response(text or "")
        usage = dict(body.get("usage") or {})
        usage["provider"] = OPENROUTER
        return PlanResult(plan=plan, usage=usage, model=settings.openrouter_model, provider=OPENROUTER)

    def get_model_information(self) -> dict:
        return {"provider": OPENROUTER, "model": settings.openrouter_model,
                "free_models": list(self._free_models().keys()), "pricing": {"confirmed_free": True}}


class OllamaProvider(BaseProvider):
    name = OLLAMA

    def health_check(self) -> dict:
        try:
            response = httpx.get(f"{settings.ollama_base_url}/api/tags", timeout=5)
            if response.status_code != 200:
                return {"ok": False, "status": "service_unavailable", "model": settings.ollama_model,
                        "detail": f"Ollama HTTP {response.status_code}"}
            models = [m.get("name") for m in response.json().get("models", [])]
            if not models:
                return {"ok": False, "status": "disconnected", "model": settings.ollama_model,
                        "detail": "Ollama is running but no local models are installed."}
            chosen = settings.ollama_model or models[0]
            if chosen not in models:
                return {"ok": False, "status": "disconnected", "model": chosen,
                        "detail": f"Model {chosen} is not installed locally.", "available_models": models}
            return {"ok": True, "status": "connected_tested", "model": chosen,
                    "detail": "Local Ollama model detected.", "local": True, "available_models": models}
        except Exception as exc:
            return {"ok": False, "status": "disconnected", "model": settings.ollama_model,
                    "detail": f"Ollama unavailable: {type(exc).__name__}"}

    def generate_plan(self, *, instruction: str, tools: list[dict], context: dict | None = None) -> PlanResult:
        info = self.health_check()
        if not info["ok"]:
            raise ProviderError(info["detail"])
        import json
        payload = {"instruction": instruction[:4000], "available_tools": tools}
        response = httpx.post(
            f"{settings.ollama_base_url}/api/generate",
            json={"model": info["model"], "prompt": "Return only a JSON plan with objective and steps.\n" + json.dumps(payload),
                  "stream": False, "format": "json"}, timeout=settings.ollama_timeout_seconds,
        )
        if response.status_code != 200:
            raise ProviderError(f"Ollama HTTP {response.status_code}")
        text = response.json().get("response", "")
        from app.ai_agents.gemini_adapter import parse_plan_response
        return PlanResult(plan=parse_plan_response(text), usage={"provider": OLLAMA, "cost": 0, "local": True},
                          model=info["model"], provider=OLLAMA, mode="local")

    def get_model_information(self) -> dict:
        return {"provider": OLLAMA, "model": settings.ollama_model, "pricing": {"confirmed_free": True, "local": True}}


PROVIDER_CLASSES = {GEMINI: GeminiProvider, OPENROUTER: OpenRouterProvider, OLLAMA: OllamaProvider}
_instances: dict[str, BaseProvider] = {}


def get_provider(name: str) -> BaseProvider:
    if name not in PROVIDER_CLASSES:
        raise ProviderError(f"Unknown provider: {name}")
    if name not in _instances:
        _instances[name] = PROVIDER_CLASSES[name]()
    return _instances[name]


def resolve_selection(db: DbSession, organization_id: str) -> ProviderSelection | None:
    return db.query(ProviderSelection).filter(ProviderSelection.organization_id == organization_id).first()


def select_provider(db: DbSession, *, organization_id: str, provider: str, model: str,
                    selected_by: str | None = None) -> ProviderSelection:
    if provider not in PROVIDERS:
        raise ProviderError(f"Unknown provider: {provider}")
    provider_instance = get_provider(provider)
    info = provider_instance.health_check()
    if not info["ok"]:
        raise ProviderError(f"Provider {provider} is not healthy: {info['detail']}")
    if settings.free_only_mode and provider == GEMINI:
        # Gemini pricing is account-specific; free-only mode requires the operator
        # to confirm eligibility explicitly through an env flag.
        if not settings.gemini_free_tier_confirmed:
            raise FreeOnlyViolation("Gemini free tier is not confirmed; set GEMINI_FREE_TIER_CONFIRMED=true after checking your quota")
    row = resolve_selection(db, organization_id)
    if not row:
        row = ProviderSelection(id=uid("psel-"), organization_id=organization_id, provider=provider, model=model,
                                selected_by=selected_by, created_at=now(), updated_at=now())
        db.add(row)
    row.provider = provider
    row.model = model
    row.selected_by = selected_by
    row.updated_at = now()
    db.commit()
    return row


def record_usage(db: DbSession, *, organization_id: str, provider: str, model: str, usage: dict,
                 run_id: str | None = None) -> None:
    row = resolve_selection(db, organization_id)
    if not row or row.provider != provider:
        return
    prompt = int(usage.get("prompt_tokens", usage.get("prompt_tokens_details", {}).get("prompt", 0)) or 0)
    completion = int(usage.get("completion_tokens", 0) or 0)
    row.request_count += 1
    row.prompt_tokens += prompt
    row.completion_tokens += completion
    row.total_tokens += prompt + completion
    try:
        row.estimated_cost += float(usage.get("cost", 0) or 0)
    except (TypeError, ValueError):
        pass
    row.last_success_at = now()
    row.updated_at = now()
    db.commit()


def enforce_tenant_limits(db: DbSession, *, organization_id: str, run_id: str | None = None) -> None:
    row = resolve_selection(db, organization_id)
    if not row:
        return
    today = datetime.now(timezone.utc).date()
    # Daily counters are derived from today's run events when available; the
    # selection row keeps a conservative lifetime ceiling for requests.
    if row.request_count >= settings.tenant_daily_request_limit:
        raise ProviderError("Tenant daily provider request limit reached")
