from __future__ import annotations

import re
from typing import Any

REDACTED = "<REDACTED>"
_PATTERN = r"api[_-]?key|token|secret|password"
_SECRET_RE = re.compile(f"({_PATTERN})", re.IGNORECASE)
_KV_RE = re.compile(rf"(?i)\b({_PATTERN})\b\s*[:=]\s*(\"[^\"]*\"|'[^']*'|\S+)")

# Token *counts* are telemetry, not credentials. Explicit allowlist so that
# e.g. "access_tokens" is still redacted.
SAFE_KEYS = frozenset(
    {
        "max_tokens",
        "token_spend",
        "tokens_spent",
        "tokens_used",
        "token_budget",
        "budget_cap",
        "prompt_tokens",
        "completion_tokens",
        "total_tokens",
    }
)


def is_sensitive_key(key: str) -> bool:
    return key.lower() not in SAFE_KEYS and _SECRET_RE.search(key) is not None


def redact(text: str) -> str:
    """Best-effort redaction of key=value / key: value secrets in text. Not a guarantee."""
    if not text:
        return text
    return _KV_RE.sub(rf"\1={REDACTED}", text)


def redact_data(obj: Any) -> Any:
    """Recursively mask sensitive dict keys and key=value text in strings."""
    if isinstance(obj, dict):
        return {
            str(k): (REDACTED if is_sensitive_key(str(k)) else redact_data(v)) for k, v in obj.items()
        }
    if isinstance(obj, (list, tuple)):
        return [redact_data(v) for v in obj]
    if isinstance(obj, str):
        return redact(obj)
    return obj
