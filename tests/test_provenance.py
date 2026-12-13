import dataclasses
import hashlib
import json

from genius_brain.adapters.jsonl_sink import JsonlProvenanceSink
from genius_brain.infra.canonical import canonical_json, fingerprint
from genius_brain.infra.provenance import GENESIS_HASH, ProvEvent, ProvenanceLog, first_invalid, verify_chain


def fixed_log(**kw):  # type: ignore[no-untyped-def]
    return ProvenanceLog(clock=lambda: "2026-01-01T00:00:00Z", **kw)


def test_canonical_json_is_order_independent_and_compact() -> None:
    assert canonical_json({"b": 1, "a": [1, 2]}) == '{"a":[1,2],"b":1}'
    assert canonical_json({"a": 1, "b": 2}) == canonical_json({"b": 2, "a": 1})


def test_record_hash_matches_independent_sha256() -> None:
    rec = fixed_log().append(ProvEvent.OUTCOME, "T1", {"z": 1, "a": "x"})
    manual = json.dumps(
        {
            "event": "outcome",
            "index": 0,
            "payload": {"a": "x", "z": 1},
            "prev_hash": GENESIS_HASH,
            "task_id": "T1",
            "timestamp": "2026-01-01T00:00:00Z",
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    assert rec.hash == hashlib.sha256(manual.encode()).hexdigest()
    assert rec.hash == fingerprint(rec.body())


def test_chain_links_and_verifies() -> None:
    log = fixed_log()
    a = log.append(ProvEvent.ROUTE_ADVICE, "T", {"n": 1})
    b = log.append(ProvEvent.OUTCOME, "T", {"n": 2})
    assert a.prev_hash == GENESIS_HASH and b.prev_hash == a.hash
    assert log.verify() and log.head == b.hash


def test_tampering_is_detected() -> None:
    log = fixed_log()
    for i in range(3):
        log.append(ProvEvent.OUTCOME, "T", {"i": i})
    recs = list(log.records)
    forged = dataclasses.replace(recs[1], payload={"i": 99})
    assert first_invalid([recs[0], forged, recs[2]]) == 1
    assert not verify_chain([recs[0], recs[2]])  # dropped record breaks the chain


def test_same_inputs_same_hashes() -> None:
    def build() -> str:
        log = fixed_log()
        log.append(ProvEvent.OUTCOME, "T", {"a": 1})
        return log.append(ProvEvent.OUTCOME, "T", {"b": 2}).hash

    assert build() == build()


def test_payload_is_deep_copied() -> None:
    src = {"nested": {"x": 1}}
    log = fixed_log()
    log.append(ProvEvent.OUTCOME, "T", src)
    src["nested"]["x"] = 2
    assert log.verify()


def test_secrets_never_hashed_or_sunk(tmp_path) -> None:  # type: ignore[no-untyped-def]
    path = tmp_path / "prov.jsonl"
    log = fixed_log(sink=JsonlProvenanceSink(path))
    log.append(ProvEvent.OUTCOME, "T", {"api_key": "sk-SECRET", "note": "password=hunter2"})
    text = path.read_text()
    assert "sk-SECRET" not in text and "hunter2" not in text
    assert json.loads(text.splitlines()[0])["hash"] == log.head
