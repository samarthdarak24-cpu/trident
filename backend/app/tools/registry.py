"""Governed tool registry.

A tool definition declares its JSON Schema, permission, risk, provider, timeout,
handler and verification method. The runtime never calls a handler directly for a
material operation: it calls the AIGuard gateway, which validates/authorizes, then
the gateway invokes the handler once. Real external tools use official APIs.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Callable

import httpx

from app.core.config import settings
from app.governance import execute_tool as execute_synthetic_tool

LOW, MEDIUM, HIGH, CRITICAL = "low", "medium", "high", "critical"


@dataclass
class ToolSpec:
    name: str
    description: str
    input_schema: dict
    risk: str
    provider: str
    permission: str
    handler: Callable[[dict], dict]
    timeout_seconds: int = 20
    verify: Callable[[dict, dict], dict] | None = None
    synthetic: bool = False
    tags: list[str] = field(default_factory=list)
    organization_id: str | None = None

    def public(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
            "risk": self.risk,
            "provider": self.provider,
            "permission": self.permission,
            "synthetic": self.synthetic,
            "tags": self.tags,
            "timeout_seconds": self.timeout_seconds,
            "organization_id": self.organization_id,
            "verification": "re-fetch" if self.verify else "gateway-decision-only",
        }


# ------------------------------------------------------------------ GitHub
_REPO_SLUG = re.compile(r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")
_GITHUB_TIMEOUT = httpx.Timeout(settings.github_timeout_seconds)


def _github_headers() -> dict:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "aiguard-agent-platform"}
    if settings.github_token:
        headers["Authorization"] = f"Bearer {settings.github_token}"
    return headers


def _github_get(path: str, params: dict | None = None) -> dict:
    url = f"{settings.github_api_base.rstrip('/')}{path}"
    with httpx.Client(timeout=_GITHUB_TIMEOUT, headers=_github_headers(), follow_redirects=False) as client:
        response = client.get(url, params=params)
    if response.status_code == 404:
        raise RuntimeError("GitHub repository not found (404).")
    if response.status_code == 403 and "rate limit" in response.text.lower():
        raise RuntimeError("GitHub API rate limit reached. Configure GITHUB_TOKEN to raise the limit.")
    if response.status_code >= 400:
        raise RuntimeError(f"GitHub API returned HTTP {response.status_code}.")
    payload = response.json()
    if not isinstance(payload, (dict, list)):
        raise RuntimeError("GitHub API returned an unexpected payload shape.")
    return {"http_status": response.status_code, "payload": payload}


def github_repo_info(args: dict) -> dict:
    """Real call to the GitHub public REST API. No credentials required for public repos."""
    repo = str(args.get("repo", "")).strip().strip("/")
    if not _REPO_SLUG.match(repo):
        raise ValueError("repo must be in 'owner/name' format (letters, digits, '.', '_', '-').")
    start = time.perf_counter()
    out = _github_get(f"/repos/{repo}")
    data = out["payload"]
    result = {
        "id": data.get("id"),
        "full_name": data.get("full_name"),
        "description": data.get("description"),
        "html_url": data.get("html_url"),
        "default_branch": data.get("default_branch"),
        "stargazers_count": data.get("stargazers_count"),
        "open_issues_count": data.get("open_issues_count"),
        "updated_at": data.get("updated_at"),
        "private": data.get("private"),
        "source": "github-public-api",
    }
    result["duration_ms"] = max(0, round((time.perf_counter() - start) * 1000))
    return result


def github_repo_verify(args: dict, result: dict) -> dict:
    """Verification: re-fetch the repository and compare its stable provider id."""
    repo = str(args.get("repo", "")).strip().strip("/")
    try:
        again = github_repo_info({"repo": repo})
        matched = bool(result.get("id")) and result.get("id") == again.get("id")
        return {
            "status": "verified" if matched else "mismatch",
            "method": "re-fetch",
            "provider_reference": result.get("html_url", ""),
            "detail": {"expected_id": result.get("id"), "observed_id": again.get("id")},
        }
    except Exception as exc:  # verification failure is reported, never hidden
        return {"status": "failed", "method": "re-fetch", "detail": {"error": f"{type(exc).__name__}: {exc}"}}


def github_search_repos(args: dict) -> dict:
    query = str(args.get("query", "")).strip()
    if not query or len(query) > 120:
        raise ValueError("query must be 1-120 characters.")
    if re.search(r"[;|`$\\]", query):
        raise ValueError("query contains unsupported characters.")
    per_page = int(args.get("per_page", 5))
    per_page = max(1, min(per_page, 10))
    start = time.perf_counter()
    out = _github_get("/search/repositories", params={"q": query, "per_page": per_page, "sort": "stars"})
    items = out["payload"].get("items", []) if isinstance(out["payload"], dict) else []
    result = {
        "total_count": out["payload"].get("total_count", 0) if isinstance(out["payload"], dict) else 0,
        "items": [
            {
                "id": item.get("id"), "full_name": item.get("full_name"),
                "description": item.get("description"), "html_url": item.get("html_url"),
                "stargazers_count": item.get("stargazers_count"),
            }
            for item in items[:per_page]
        ],
        "source": "github-public-api",
    }
    result["duration_ms"] = max(0, round((time.perf_counter() - start) * 1000))
    return result


def github_search_verify(args: dict, result: dict) -> dict:
    items = result.get("items") or []
    if not items:
        return {"status": "no-results", "method": "result-shape", "detail": {"note": "Search returned no repositories."}}
    stable = all(item.get("id") and item.get("full_name") and item.get("html_url") for item in items)
    return {
        "status": "verified" if stable else "mismatch",
        "method": "result-shape",
        "provider_reference": items[0].get("html_url", ""),
        "detail": {"checked_items": len(items), "all_have_provider_ids": stable},
    }


# --------------------------------------------------------------- registry
def _synthetic(name: str, description: str, schema: dict, risk: str, permission: str) -> ToolSpec:
    return ToolSpec(
        name=name, description=description, input_schema=schema, risk=risk,
        provider="sandbox", permission=permission,
        handler=lambda args, n=name: execute_synthetic_tool(n, args),
        synthetic=True, timeout_seconds=5,
    )


REGISTRY: dict[str, ToolSpec] = {
    "github_repo_info": ToolSpec(
        name="github_repo_info",
        description="Read public repository metadata from GitHub's official REST API (stars, branch, issues, URL).",
        input_schema={"type": "object", "properties": {"repo": {"type": "string", "pattern": "^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$"}}, "required": ["repo"], "additionalProperties": False},
        risk=LOW, provider="github", permission="read_public_data",
        handler=github_repo_info, verify=github_repo_verify, timeout_seconds=settings.github_timeout_seconds,
        tags=["external", "real", "github"],
    ),
    "github_search_repos": ToolSpec(
        name="github_search_repos",
        description="Search public GitHub repositories by keyword and return real repository metadata.",
        input_schema={"type": "object", "properties": {"query": {"type": "string", "minLength": 1, "maxLength": 120}, "per_page": {"type": "integer", "minimum": 1, "maximum": 10}}, "required": ["query"], "additionalProperties": False},
        risk=LOW, provider="github", permission="read_public_data",
        handler=github_search_repos, verify=github_search_verify, timeout_seconds=settings.github_timeout_seconds,
        tags=["external", "real", "github"],
    ),
    "get_ticket": _synthetic("get_ticket", "Read a synthetic support ticket (sandbox only).", {"type": "object", "properties": {"ticket_id": {"type": "string"}}, "required": ["ticket_id"]}, LOW, "read_records"),
    "search_customer": _synthetic("search_customer", "Search synthetic customers (sandbox only).", {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}, MEDIUM, "read_records"),
    "get_customer_details": _synthetic("get_customer_details", "Read synthetic customer details (sandbox only).", {"type": "object", "properties": {"customer_id": {"type": "string"}}, "required": ["customer_id"]}, LOW, "read_records"),
    "send_email": _synthetic("send_email", "Record an email in the simulator; nothing is actually sent.", {"type": "object", "properties": {"to": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}}, "required": ["to", "subject", "body"]}, HIGH, "send_email"),
    "export_customers": _synthetic("export_customers", "Simulate a customer export (sandbox only).", {"type": "object", "properties": {"format": {"type": "string"}}, "required": ["format"]}, HIGH, "export_records"),
    "read_external_document": _synthetic("read_external_document", "Read a synthetic untrusted document (sandbox only).", {"type": "object", "properties": {"doc_id": {"type": "string"}}, "required": ["doc_id"]}, MEDIUM, "read_records"),
    "create_report": ToolSpec(
        name="create_report", description="Create a structured report artifact from verified tool results.",
        input_schema={"type": "object", "properties": {"title": {"type": "string", "minLength": 1, "maxLength": 120}, "summary": {"type": "string", "maxLength": 4000}}, "required": ["title", "summary"]},
        risk=LOW, provider="aiguard", permission="create_internal_record",
        handler=lambda args: {"title": args.get("title"), "summary": args.get("summary"), "status": "created", "source": "aiguard-runtime"},
        timeout_seconds=5,
    ),
}


def get_tool(name: str, organization_id: str | None = None) -> ToolSpec | None:
    """Resolve a tool for a tenant. Dynamic tenant tools take precedence."""
    try:
        from app.tools.dynamic import current_organization, get as get_dynamic
        dynamic_spec = get_dynamic(organization_id or current_organization(), name)
        if dynamic_spec:
            return dynamic_spec
    except Exception:
        pass
    spec = REGISTRY.get(name)
    if spec is None and settings.enable_browser and name in ("browser_extract", "browser_fill_form"):
        from app.tools.browser import browser_tool_specs
        return next((s for s in browser_tool_specs() if s.name == name), None)
    return spec


def all_specs() -> list[ToolSpec]:
    specs = list(REGISTRY.values())
    if settings.enable_browser:
        from app.tools.browser import browser_tool_specs
        specs.extend(browser_tool_specs())
    return specs


def tool_names(include_synthetic: bool = True) -> list[str]:
    return [spec.name for spec in all_specs() if include_synthetic or not spec.synthetic]


def public_registry(include_synthetic: bool = True) -> list[dict]:
    return [spec.public() for spec in all_specs() if include_synthetic or not spec.synthetic]


def validate_arguments(spec: ToolSpec, args: dict) -> str | None:
    """Validate arguments against the declared JSON Schema (no raw SQL, no shell)."""
    try:
        import jsonschema
        jsonschema.validate(args, spec.input_schema)
    except Exception as exc:
        return f"Invalid arguments for {spec.name}: {getattr(exc, 'message', str(exc))[:220]}"
    return None
