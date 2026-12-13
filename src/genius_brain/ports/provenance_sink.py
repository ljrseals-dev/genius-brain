"""Port: append-only external sink for provenance records."""

from __future__ import annotations

from typing import Any, Mapping, Protocol


class ProvenanceSink(Protocol):
    def write(self, record: Mapping[str, Any]) -> None: ...
