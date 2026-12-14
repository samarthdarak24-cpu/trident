"""Webhook signature validation and SSRF-safe URL checks."""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import time
from urllib.parse import urlparse

from app.core.exceptions import ApiError

_PRIVATE = [ipaddress.ip_network(n) for n in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8",
    "169.254.0.0/16", "::1/128", "fc00::/7", "fe80::/10", "0.0.0.0/8",
)]


def verify_signature(payload: bytes, signature: str, secret: str, tolerance_seconds: int = 300) -> bool:
    """Validate an HMAC-SHA256 webhook signature with a timestamp.

    Expected header format: ``t=<unix>,v1=<hex>``. Constant-time comparison.
    Rejects replays outside the tolerance window.
    """
    if not secret or not signature:
        return False
    parts = dict(p.split("=", 1) for p in signature.split(",") if "=" in p)
    timestamp, received = parts.get("t"), parts.get("v1")
    if not timestamp or not received:
        return False
    try:
        ts = int(timestamp)
    except ValueError:
        return False
    if abs(time.time() - ts) > tolerance_seconds:
        return False
    expected = hmac.new(secret.encode(), f"{timestamp}.".encode() + payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, received)


def assert_public_url(url: str, allowed_domains: tuple[str, ...] = ()) -> str:
    """Block SSRF: only https, no credentials, no private IPs, optional domain allowlist."""
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise ApiError(400, "Only https URLs are allowed.")
    if parsed.username or parsed.password:
        raise ApiError(400, "URLs with embedded credentials are not allowed.")
    host = (parsed.hostname or "").lower()
    if not host:
        raise ApiError(400, "URL has no host.")
    if allowed_domains:
        if not any(host == d or host.endswith("." + d) for d in allowed_domains):
            raise ApiError(400, f"Host is not in the allowed domain list: {host}")
    try:
        ip = ipaddress.ip_address(host)
        if any(ip in network for network in _PRIVATE):
            raise ApiError(400, "Private or loopback addresses are not allowed.")
    except ValueError:
        pass  # hostname, not literal IP — resolve-time protection belongs in the egress proxy
    return url
