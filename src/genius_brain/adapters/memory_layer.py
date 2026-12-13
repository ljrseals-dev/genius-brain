"""STUB 5-Senses Knowledge & Memory layer (in-process dict)."""

from __future__ import annotations

import json
from typing import Any, Mapping


class InMemoryKnowledgeMemory:
    """STUB. Values are deep-copied via JSON so callers cannot mutate stored state."""

    def __init__(self) -> None:
        self._store: dict[tuple[str, str], str] = {}

    def put(self, namespace: str, key: str, value: Mapping[str, Any]) -> None:
        self._store[(namespace, key)] = json.dumps(dict(value), sort_keys=True)

    def get(self, namespace: str, key: str) -> dict[str, Any] | None:
        raw = self._store.get((namespace, key))
        return None if raw is None else dict(json.loads(raw))
