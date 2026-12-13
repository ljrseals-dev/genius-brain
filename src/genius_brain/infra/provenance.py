"""Immutable, hash-chained provenance log.

record.hash = SHA-256(canonical_json({index, prev_hash, timestamp, event, task_id, payload}))
Payloads are redacted *before* hashing, so secrets never enter the chain.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Mapping, Sequence

from genius_brain.infra.canonical import canonical_json, fingerprint
from genius_brain.infra.redact import redact
from genius_brain.ports.provenance_sink import ProvenanceSink

GENESIS_HASH = "0" * 64


class ProvEvent(str, Enum):
    ROUTE_ADVICE = "route_advice"
    OUTCOME = "outcome"
    GEAR_CHANGE = "gear_change"
    RETRY_HALT = "retry_halt"
    SENSITIVITY_UPDATE = "sensitivity_update"
    BRAIN_C_APPROVAL = "brain_c_approval"  # written by Brain-C, never by the router


@dataclass(frozen=True)
class ProvenanceRecord:
    index: int
    prev_hash: str
    timestamp: str
    event: str
    task_id: str
    payload: Mapping[str, Any]
    hash: str

    def body(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "prev_hash": self.prev_hash,
            "timestamp": self.timestamp,
            "event": self.event,
            "task_id": self.task_id,
            "payload": self.payload,
        }

    def to_dict(self) -> dict[str, Any]:
        return {**self.body(), "hash": self.hash}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def first_invalid(records: Sequence[ProvenanceRecord]) -> int | None:
    """Index of the first record failing linkage or hash checks, else None."""
    prev = GENESIS_HASH
    for i, rec in enumerate(records):
        if rec.index != i or rec.prev_hash != prev or rec.hash != fingerprint(rec.body()):
            return i
        prev = rec.hash
    return None


def verify_chain(records: Sequence[ProvenanceRecord]) -> bool:
    return first_invalid(records) is None


class ProvenanceLog:
    def __init__(
        self,
        clock: Callable[[], str] | None = None,
        sink: ProvenanceSink | None = None,
    ) -> None:
        self._clock = clock or _utc_now
        self._sink = sink
        self._records: list[ProvenanceRecord] = []

    @property
    def records(self) -> tuple[ProvenanceRecord, ...]:
        return tuple(self._records)

    @property
    def head(self) -> str:
        return self._records[-1].hash if self._records else GENESIS_HASH

    def append(self, event: ProvEvent, task_id: str, payload: Mapping[str, Any]) -> ProvenanceRecord:
        # redact -> canonical round-trip (deep copy, JSON-safe) -> hash
        clean = json.loads(canonical_json(redact(dict(payload))))
        partial = ProvenanceRecord(
            index=len(self._records),
            prev_hash=self.head,
            timestamp=self._clock(),
            event=event.value,
            task_id=task_id,
            payload=clean,
            hash="",
        )
        record = ProvenanceRecord(**{**partial.__dict__, "hash": fingerprint(partial.body())})
        self._records.append(record)
        if self._sink is not None:
            self._sink.write(record.to_dict())
        return record

    def verify(self) -> bool:
        return verify_chain(self._records)
