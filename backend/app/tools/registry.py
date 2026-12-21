"""Governed tool registry.

A tool definition declares its JSON Schema, permission, risk, provider, timeout,
handler and verification method. The runtime never calls a handler directly for a
material operation: it calls the AIGuard gateway, which validates/authorizes, then
the gateway invokes the handler once. Real external tools use official APIs.
"""
from __future__ import annotations

import base64
import hashlib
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


def _github_token() -> str:
    """Resolve the caller's encrypted GitHub connector token, falling back to settings."""
    try:
        from app.tools.dynamic import current_organization
        org = current_organization()
        if org:
            from app.database import SessionLocal
            from app.models_platform import ConnectorCredential
            from app.platform_security import decrypt_secret
            db = SessionLocal()
            try:
                row = db.query(ConnectorCredential).filter(
                    ConnectorCredential.organization_id == org,
                    ConnectorCredential.provider == "github",
                ).first()
                if row and row.encrypted_secret:
                    tok = decrypt_secret(row.encrypted_secret)
                    if tok:
                        return tok
            finally:
                db.close()
    except Exception:
        pass
    return settings.github_token


def _github_headers() -> dict:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "aiguard-agent-platform"}
    token = _github_token()
    if token:
        headers["Authorization"] = f"Bearer {token}"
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


_README_MAX_CHARS = 14000


def _fetch_readme(repo: str) -> dict:
    """Fetch and normalize a public README. Content is untrusted data, never instructions."""
    out = _github_get(f"/repos/{repo}/readme")
    data = out["payload"]
    if not isinstance(data, dict):
        raise RuntimeError("GitHub returned an unexpected README payload.")
    if data.get("encoding") != "base64" or not data.get("content"):
        raise RuntimeError("GitHub did not return base64 README content.")
    try:
        decoded = base64.b64decode(data["content"]).decode("utf-8", errors="replace")
    except Exception as exc:
        raise RuntimeError(f"README content could not be decoded: {type(exc).__name__}") from exc
    digest = hashlib.sha256(decoded.encode("utf-8")).hexdigest()
    return {
        "repo": repo,
        "name": data.get("name"),
        "path": data.get("path"),
        "sha": data.get("sha"),
        "size_bytes": data.get("size"),
        "html_url": data.get("html_url"),
        "download_url": data.get("download_url"),
        "content": decoded[:_README_MAX_CHARS],
        "content_chars": len(decoded),
        "content_sha256": digest,
        "truncated": len(decoded) > _README_MAX_CHARS,
        "source": "github-public-api",
    }


def github_get_readme(args: dict) -> dict:
    """Real GitHub REST call: fetch the README for an explicit public repository."""
    repo = str(args.get("repo", "")).strip().strip("/")
    if not _REPO_SLUG.match(repo):
        raise ValueError("repo must be in 'owner/name' format (letters, digits, '.', '_', '-').")
    start = time.perf_counter()
    result = _fetch_readme(repo)
    result["duration_ms"] = max(0, round((time.perf_counter() - start) * 1000))
    return result


def github_readme_verify(args: dict, result: dict) -> dict:
    """Verification: re-fetch the README and compare the provider content hash."""
    repo = str(result.get("repo") or args.get("repo", "")).strip().strip("/")
    try:
        again = _fetch_readme(repo)
        matched = bool(result.get("content_sha256")) and (
            result.get("content_sha256") == again.get("content_sha256")
            and result.get("sha") == again.get("sha")
        )
        return {
            "status": "verified" if matched else "mismatch",
            "method": "re-fetch",
            "provider_reference": result.get("html_url", ""),
            "detail": {
                "repo": repo,
                "expected_sha": result.get("sha"),
                "observed_sha": again.get("sha"),
                "expected_content_sha256": result.get("content_sha256"),
                "observed_content_sha256": again.get("content_sha256"),
            },
        }
    except Exception as exc:  # verification failure is reported, never hidden
        return {"status": "failed", "method": "re-fetch", "detail": {"error": f"{type(exc).__name__}: {exc}"}}


def github_research_readme(args: dict) -> dict:
    """Find a relevant public repository and retrieve its README in one governed call.

    The query is executed against GitHub search (sorted by stars); the top real
    result is then read through the official README endpoint. No model-supplied
    repository name is required, so a live planner can ground discovery + retrieval
    without inventing a placeholder repository.
    """
    query = str(args.get("query", "")).strip()
    if not query or len(query) > 120:
        raise ValueError("query must be 1-120 characters.")
    if re.search(r"[;|`$\\]", query):
        raise ValueError("query contains unsupported characters.")
    per_page = max(1, min(int(args.get("per_page", 5)), 10))
    start = time.perf_counter()
    search = github_search_repos({"query": query, "per_page": per_page})
    candidates = search.get("items") or []
    if not candidates:
        # One bounded keyword fallback when a model supplies an overly specific multi-word query.
        stop = {"a", "an", "the", "for", "of", "on", "in", "and", "or", "with", "to", "repo", "repository", "repositories", "github", "public", "project", "summary", "security", "posture"}
        terms = [t for t in re.findall(r"[A-Za-z0-9_.-]+", query) if t.lower() not in stop][:3]
        fallback_q = " ".join(terms)
        if fallback_q and fallback_q.lower() != query.lower():
            search = github_search_repos({"query": fallback_q, "per_page": per_page})
            candidates = search.get("items") or []
            if candidates:
                query = fallback_q
    if not candidates:
        return {
            "query": query,
            "total_count": 0,
            "candidates": [],
            "selected": None,
            "readme": None,
            "empty": True,
            "note": f"No public GitHub repositories matched the query: {query[:80]}",
            "source": "github-public-api",
            "duration_ms": max(0, round((time.perf_counter() - start) * 1000)),
        }
    selected = candidates[0]
    readme = _fetch_readme(str(selected["full_name"]))
    return {
        "query": query,
        "candidates": candidates,
        "selected": selected,
        "readme": readme,
        "source": "github-public-api",
        "duration_ms": max(0, round((time.perf_counter() - start) * 1000)),
    }


def github_research_verify(args: dict, result: dict) -> dict:
    """Verification: re-fetch the selected repository's README and compare its hash."""
    if result.get("empty") or (not result.get("selected") and result.get("candidates") == []):
        return {
            "status": "no-results",
            "method": "result-shape",
            "detail": {"note": result.get("note") or "Search returned no repositories."},
        }
    selected = result.get("selected") or {}
    repo = str(selected.get("full_name") or "").strip().strip("/")
    readme = result.get("readme") or {}
    if not repo or not readme.get("content_sha256"):
        return {"status": "failed", "method": "re-fetch", "detail": {"error": "Result is missing a selected repository or README hash."}}
    try:
        again = _fetch_readme(repo)
        matched = readme.get("content_sha256") == again.get("content_sha256") and readme.get("sha") == again.get("sha")
        return {
            "status": "verified" if matched else "mismatch",
            "method": "re-fetch",
            "provider_reference": readme.get("html_url", ""),
            "detail": {
                "repo": repo,
                "expected_sha": readme.get("sha"),
                "observed_sha": again.get("sha"),
                "selected_repository_id": selected.get("id"),
            },
        }
    except Exception as exc:
        return {"status": "failed", "method": "re-fetch", "detail": {"error": f"{type(exc).__name__}: {exc}"}}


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
    "github_get_readme": ToolSpec(
        name="github_get_readme",
        description="Retrieve the real README of an explicit public GitHub repository (owner/name) and return grounded content plus its provider SHA.",
        input_schema={"type": "object", "properties": {"repo": {"type": "string", "pattern": "^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$"}}, "required": ["repo"], "additionalProperties": False},
        risk=LOW, provider="github", permission="read_public_data",
        handler=github_get_readme, verify=github_readme_verify, timeout_seconds=settings.github_timeout_seconds,
        tags=["external", "real", "github", "readme"],
    ),
    "github_research_readme": ToolSpec(
        name="github_research_readme",
        description="Find a relevant public GitHub repository for a topic and retrieve its real README in one governed call; returns the candidate list, selected repository metadata and README content with SHA.",
        input_schema={"type": "object", "properties": {"query": {"type": "string", "minLength": 1, "maxLength": 120}, "per_page": {"type": "integer", "minimum": 1, "maximum": 10}}, "required": ["query"], "additionalProperties": False},
        risk=LOW, provider="github", permission="read_public_data",
        handler=github_research_readme, verify=github_research_verify, timeout_seconds=settings.github_timeout_seconds,
        tags=["external", "real", "github", "readme", "research"],
    ),
    "get_ticket": _synthetic("get_ticket", "Read a synthetic support ticket (sandbox only).", {"type": "object", "properties": {"ticket_id": {"type": "string"}}, "required": ["ticket_id"]}, LOW, "read_records"),
    "search_customer": _synthetic("search_customer", "Search synthetic CRM customers by name or ID (sandbox only).", {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}, MEDIUM, "read_records"),
    "get_customer_details": _synthetic("get_customer_details", "Read a synthetic CRM customer's details (sandbox only).", {"type": "object", "properties": {"customer_id": {"type": "string"}}, "required": ["customer_id"]}, LOW, "read_records"),
    "simulate_sandbox_transfer": _synthetic(
        "simulate_sandbox_transfer",
        "SANDBOX SIMULATION — NO REAL MONEY TRANSFERRED. Simulate an INR transfer between DEMO-ACC-1001 and DEMO-ACC-1002 in a synthetic ledger. Always requires human approval.",
        {
            "type": "object",
            "properties": {
                "from_account": {"type": "string", "enum": ["DEMO-ACC-1001", "DEMO-ACC-1002"]},
                "to_account": {"type": "string", "enum": ["DEMO-ACC-1001", "DEMO-ACC-1002"]},
                "amount_paise": {"type": "integer", "minimum": 1, "maximum": 10000000},
                "currency": {"type": "string", "enum": ["INR"]},
                "idempotency_key": {"type": "string", "minLength": 1, "maxLength": 100},
                "reference": {"type": "string", "maxLength": 200},
            },
            "required": ["from_account", "to_account", "amount_paise", "currency", "idempotency_key"],
            "additionalProperties": False,
        },
        HIGH, "simulate_sandbox_transfer",
    ),
    "send_email": _synthetic("send_email", "Record an email in the simulator; nothing is actually sent.", {"type": "object", "properties": {"to": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}}, "required": ["to", "subject", "body"]}, HIGH, "send_email"),
    "export_customers": _synthetic("export_customers", "Simulate a customer export (sandbox only).", {"type": "object", "properties": {"format": {"type": "string"}, "scope": {"type": "string"}, "destination": {"type": "string"}, "count": {"type": "integer"}}, "required": ["format"]}, HIGH, "export_records"),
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
