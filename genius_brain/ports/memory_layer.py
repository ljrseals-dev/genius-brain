"""Port: 5-Senses Knowledge & Memory layer (persists the sensitivity map)."""

from __future__ import annotations

from typing import Any, Mapping, Protocol


class KnowledgeMemory(Protocol):
    def put(self, namespace: str, key: str, value: Mapping[str, Any]) -> None: ...

    def get(self, namespace: str, key: str) -> dict[str, Any] | None: ...
