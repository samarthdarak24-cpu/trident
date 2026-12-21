"""Authoritative integration capability registry.

One place answers "is this integration actually implemented?" so the Providers
page, Integration Centre, provider status rows and UI copy can never disagree.
A provider is only "connectable" when an adapter exists; configuration alone
never turns an unimplemented placeholder into a live connection.
"""
from __future__ import annotations

CAPABILITIES: dict[str, dict] = {
    "github": {
        "name": "GitHub",
        "implemented": True,
        "connectable": True,
        "status": "live-capable",
        "description": "Public repository search, metadata and README retrieval via the official GitHub REST API.",
        "secret_hint": "Optional personal access token to raise the rate limit (public data works without it).",
        "oauth": False,
        "tools": ["github_repo_info", "github_search_repos", "github_get_readme", "github_research_readme"],
    },
    "google_workspace": {
        "name": "Google Workspace",
        "implemented": True,
        "connectable": True,
        "status": "oauth-required",
        "description": "Gmail, Drive and Calendar via OAuth 2.0.",
        "secret_hint": "Requires GOOGLE OAuth client credentials + refresh token. Not configured in this environment.",
        "oauth": True,
        "tools": ["gmail_list_messages", "gmail_get_message", "gmail_search_messages", "gmail_create_draft", "gmail_send_message"],
    },
    "slack": {
        "name": "Slack",
        "implemented": False,
        "connectable": False,
        "status": "not-implemented",
        "description": "Slack adapter is NOT implemented in this build. No Slack tools exist and no live connection can be made.",
        "secret_hint": "No Slack adapter exists; configuring a token cannot create a connection. This row is a documented placeholder only.",
        "oauth": False,
        "tools": [],
    },
    "mcp": {
        "name": "MCP servers",
        "implemented": True,
        "connectable": True,
        "status": "discovery",
        "description": "Discover tools from a configured Model Context Protocol server.",
        "secret_hint": "Configure MCP_SERVER_COMMAND; discovered tools must be registered and approved before use.",
        "oauth": False,
        "tools": [],
    },
}

SLACK_NOT_IMPLEMENTED_DETAIL = (
    "NOT IMPLEMENTED: no Slack adapter exists in this codebase; placeholder row only, never connected."
)


def capability(provider: str) -> dict | None:
    entry = CAPABILITIES.get(provider)
    return dict(entry) if entry else None


def capabilities() -> dict[str, dict]:
    return {key: dict(value) for key, value in CAPABILITIES.items()}
