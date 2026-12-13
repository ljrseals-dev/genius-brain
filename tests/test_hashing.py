import dataclasses
import hashlib
import json

from genius_brain.adapters.in_memory_provenance_store import InMemoryProvenanceStore
from genius_brain.adapters.jsonl_provenance_store import JsonlProvenanceStore
from genius_brain.app.ledger import ProvenanceLedger, first_invalid, verify_chain
from genius_brain.domain.gears import Gear
from genius_brain.domain.models import GENESIS_HASH, FailureKind
from genius_brain.infra.hashing import canonical_json, sha256_of


def _ledger(store=None):  # type: ignore[no-untyped-def]
    return ProvenanceLedger(store or InMemoryProvenanceStore(), clock=lambda: "2026-01-01T00:00:00Z")


def test_canonical_json_stable() -> None:
    assert canonical_json({"b": 1, "a": 2}) == '{"a":2,"b":1}'


def test_sha256_deterministic() -> None:
    assert sha256_of({"x": 1}) == sha256_of({"x": 1})
    assert len(sha256_of({"x": 1})) == 64


def test_record_hash_matches_independent_computation() -> None:
    rec = _ledger().append("e", "T", Gear.HIGH, "why", FailureKind.COMPILE, "o", 5, {"k": 1})
    manual = json.dumps(rec.body(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert rec.sha256 == hashlib.sha256(manual.encode()).hexdigest()
    assert rec.prev_hash == GENESIS_HASH and rec.index == 0


def test_chain_links_and_verifies() -> None:
    led = _ledger()
    a = led.append("a", "T")
    b = led.append("b", "T")
    assert b.prev_hash == a.sha256 and led.verify() and led.head == b.sha256


def test_tamper_and_deletion_detected() -> None:
    led = _ledger()
    for i in range(3):
        led.append("e", "T", token_spend=i)
    recs = led.records()
    forged = dataclasses.replace(recs[1], token_spend=999)
    assert first_invalid([recs[0], forged, recs[2]]) == 1
    assert not verify_chain([recs[0], recs[2]])


def test_ledger_resumes_from_existing_store() -> None:
    store = InMemoryProvenanceStore()
    _ledger(store).append("a", "T")
    led2 = _ledger(store)
    led2.append("b", "T")
    assert led2.verify() and len(store.all()) == 2


def test_jsonl_roundtrip_preserves_enums_and_chain(tmp_path) -> None:  # type: ignore[no-untyped-def]
    store = JsonlProvenanceStore(tmp_path / "p.jsonl")
    led = _ledger(store)
    led.append("e", "T", Gear.MAX, failure_kind=FailureKind.SECURITY_FLAG, extra={"a": 1})
    loaded = store.all()
    assert loaded[0].gear is Gear.MAX and loaded[0].failure_kind is FailureKind.SECURITY_FLAG
    assert verify_chain(loaded)
