"""Secret redaction. Keys/values matching (api[_-]?key|token|secret|password) are masked."""

from __future__ import annotations

import re
from typing import Any

REDACTED = "[REDACTED]"
_SENSITIVE = r"api[_-]?key|token|secret|password"
_KEY_RE = re.compile(f"({_SENSITIVE})", re.IGNORECASE)
_VALUE_RE = re.compile(
    rf"(?i)\b({_SENSITIVE})\b(\s*[:=]\s*)(\"[^\"]*\"|'[^']*'|\S+)"
)

# Token *counts* are telemetry, not credentials. Explicit allowlist (not a suffix
# rule) so keys like "access_tokens" are still redacted.
SAFE_KEYS = frozenset(
    {
        "max_tokens",
        "tokens_spent",
        "tokens_used",
        "prompt_tokens",
        "completion_tokens",
        "total_tokens",
        "mean_extra_tokens",
    }
)


def is_sensitive_key(key: str) -> bool:
    return key.lower() not in SAFE_KEYS and _KEY_RE.search(key) is not None


def redact_text(text: str) -> str:
    return _VALUE_RE.sub(rf"\1\2{REDACTED}", text)


def redact(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {
            str(k): (REDACTED if is_sensitive_key(str(k)) else redact(v)) for k, v in obj.items()
        }
    if isinstance(obj, (list, tuple)):
        return [redact(v) for v in obj]
    if isinstance(obj, str):
        return redact_text(obj)
    return obj
