from __future__ import annotations

import json
from dataclasses import replace
from typing import Any, Callable, Sequence

from genius_brain.domain.gears import Gear
from genius_brain.domain.models import GENESIS_HASH, FailureKind, ProvenanceRecord
from genius_brain.infra.hashing import canonical_json, sha256_of
from genius_brain.infra.redaction import redact, redact_data
from genius_brain.ports.provenance_store import ProvenanceStore


def first_invalid(records: Sequence[ProvenanceRecord]) -> int | None:
    prev = GENESIS_HASH
    for i, rec in enumerate(records):
        if rec.index != i or rec.prev_hash != prev or rec.sha256 != sha256_of(rec.body()):
            return i
        prev = rec.sha256
    return None


def verify_chain(records: Sequence[ProvenanceRecord]) -> bool:
    return first_invalid(records) is None


class ProvenanceLedger:
    """Append-only, hash-chained provenance. Redacts before hashing; never stores model output."""

    def __init__(self, store: ProvenanceStore, clock: Callable[[], str] | None = None) -> None:
        self._store = store
        self._clock = clock or ProvenanceRecord.now_iso
        existing = store.all()
        self._head = existing[-1].sha256 if existing else GENESIS_HASH
        self._next = len(existing)

    @property
    def head(self) -> str:
        return self._head

    def records(self) -> list[ProvenanceRecord]:
        return self._store.all()

    def verify(self) -> bool:
        return verify_chain(self._store.all())

    def append(
        self,
        event: str,
        task_id: str,
        gear: Gear | None = None,
        rationale: str = "",
        failure_kind: FailureKind | None = None,
        outcome: str = "",
        token_spend: int = 0,
        extra: dict[str, Any] | None = None,
    ) -> ProvenanceRecord:
        clean_extra = json.loads(canonical_json(redact_data(extra or {})))
        draft = ProvenanceRecord(
            index=self._next,
            prev_hash=self._head,
            event=event,
            task_id=task_id,
            gear=gear,
            decision_rationale=redact(rationale),
            failure_kind=failure_kind,
            outcome=redact(outcome),
            token_spend=token_spend,
            timestamp=self._clock(),
            sha256="",
            extra=clean_extra,
        )
        record = replace(draft, sha256=sha256_of(draft.body()))
        self._store.append(record)
        self._head = record.sha256
        self._next += 1
        return record
