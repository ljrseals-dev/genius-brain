"""Append-only JSONL provenance sink."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from genius_brain.infra.canonical import canonical_json


class JsonlProvenanceSink:
    def __init__(self, path: Path) -> None:
        self._path = path

    def write(self, record: Mapping[str, Any]) -> None:
        with self._path.open("a", encoding="utf-8") as fh:
            fh.write(canonical_json(dict(record)) + "\n")
