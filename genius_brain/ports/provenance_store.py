from __future__ import annotations

from typing import Protocol

from genius_brain.domain.models import ProvenanceRecord


class ProvenanceStore(Protocol):
    def append(self, record: ProvenanceRecord) -> None: ...
    def all(self) -> list[ProvenanceRecord]: ...
