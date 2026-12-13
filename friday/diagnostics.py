"""Privacy-conscious summaries for opt-in local diagnostics."""

from __future__ import annotations

import re
from urllib.parse import urlsplit


def safe_label(value: object) -> str:
    """Keep model-controlled labels from injecting lines into diagnostic logs."""
    label = str(value)
    if len(label) > 64 or not re.fullmatch(r"[A-Za-z0-9_.-]+", label):
        return "unknown"
    return label


def endpoint_summary(value: str) -> str:
    """Show an endpoint's origin while omitting credentials, path, and query."""
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        if not parsed.scheme or not host:
            return "configured endpoint"
        rendered_host = f"[{host}]" if ":" in host else host
        port = f":{parsed.port}" if parsed.port is not None else ""
        return f"{parsed.scheme.lower()}://{rendered_host}{port}"
    except ValueError:
        return "configured endpoint"


def text_summary(value: str) -> str:
    """Describe text without including its contents in a log message."""
    return f"text chars={len(value)}"


def payload_summary(value: object) -> str:
    """Return the broad shape of a payload without serializing its values."""
    if isinstance(value, str):
        return text_summary(value)
    if isinstance(value, dict):
        success = value.get("success")
        status = f" success={success}" if isinstance(success, bool) else ""
        return f"object fields={len(value)}{status}"
    if isinstance(value, (list, tuple)):
        return f"{type(value).__name__} items={len(value)}"
    return type(value).__name__
