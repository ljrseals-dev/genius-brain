from __future__ import annotations

import json
from pathlib import Path

from genius_brain.domain.models import ProvenanceRecord
from genius_brain.infra.hashing import canonical_json


class JsonlProvenanceStore:
    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, record: ProvenanceRecord) -> None:
        with self._path.open("a", encoding="utf-8") as fh:
            fh.write(canonical_json(record.to_dict()) + "\n")

    def all(self) -> list[ProvenanceRecord]:
        if not self._path.exists():
            return []
        out: list[ProvenanceRecord] = []
        with self._path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    out.append(ProvenanceRecord.from_dict(json.loads(line)))
        return out
