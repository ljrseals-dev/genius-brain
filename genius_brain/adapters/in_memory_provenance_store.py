from __future__ import annotations

from genius_brain.domain.models import ProvenanceRecord


class InMemoryProvenanceStore:
    def __init__(self) -> None:
        self._records: list[ProvenanceRecord] = []

    def append(self, record: ProvenanceRecord) -> None:
        self._records.append(record)

    def all(self) -> list[ProvenanceRecord]:
        return list(self._records)
