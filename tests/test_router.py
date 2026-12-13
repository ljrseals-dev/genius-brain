import json

import pytest

from genius_brain.adapters.brain_c_stub import BrainCStub
from genius_brain.adapters.memory_layer import InMemoryKnowledgeMemory
from genius_brain.adapters.stackalign_stub import StackAlignAgentStub
from genius_brain.adapters.stub_provider import ScriptedStubProvider
from genius_brain.domain.models import FailureKind, Gear, Outcome, RetryAction, Task
from genius_brain.infra.provenance import ProvenanceLog
from genius_brain.ports.model_provider import ModelResponse
from genius_brain.router import GearRouter


def make() -> tuple[GearRouter, ProvenanceLog]:
    log = ProvenanceLog(clock=lambda: "2026-01-01T00:00:00Z")
    return GearRouter(log, memory=InMemoryKnowledgeMemory()), log


def test_advice_is_advisory_and_router_cannot_approve() -> None:
    router, _ = make()
    advice = router.advise(Task("T", "k", "d", 0.5))
    assert advice.advisory is True
    for forbidden in ("approve", "deliver", "execute", "run"):
        assert not hasattr(router, forbidden)


def test_every_decision_is_logged_and_chain_verifies() -> None:
    router, log = make()
    task = Task("T", "k", "d", 0.5)
    adv = router.advise(task)
    router.record_outcome(task, adv, Outcome(False, FailureKind.COMPILE, 100))
    decision = router.advise_retry(task, adv, FailureKind.COMPILE)
    assert decision.action is RetryAction.RETRY and decision.advice is not None
    assert decision.advice.gear is Gear.LOW and decision.advice.attempt == 2
    assert [r.event for r in log.records] == ["route_advice", "outcome", "gear_change"]
    assert log.verify()


def test_security_flag_escalates_to_max_and_logs_change() -> None:
    router, log = make()
    task = Task("T", "k", "d", 0.1)
    adv = router.advise(task)
    dec = router.advise_retry(task, adv, FailureKind.SECURITY_GATE)
    assert dec.advice is not None and dec.advice.gear is Gear.MAX
    assert log.records[-1].payload["to_gear"] == "max"


def test_halt_is_logged() -> None:
    router, log = make()
    task = Task("T", "k", "d", 0.9)
    adv = router.advise(task)
    dec = router.advise_retry(task, adv, FailureKind.SECURITY_GATE)
    assert dec.action is RetryAction.HALT and dec.advice is None
    assert log.records[-1].event == "retry_halt"


def test_prompt_text_and_secrets_never_reach_log() -> None:
    router, log = make()
    task = Task("T", "k", "TOP-SECRET-PROMPT", 0.5, tags=("token=abc123", "api_key: sk-zzz"))
    router.advise(task)
    blob = json.dumps([r.to_dict() for r in log.records])
    for leaked in ("TOP-SECRET-PROMPT", "abc123", "sk-zzz"):
        assert leaked not in blob
    assert task.description_sha256 in blob
    assert '"max_tokens"' in blob  # token counts survive redaction


def test_paired_runs_drive_future_advice_and_persist() -> None:
    router, _ = make()
    for i in range(3):
        router.record_paired_run(
            Task(f"P{i}", "k", "d", 0.5),
            Outcome(True, FailureKind.NONE, 500, 0.80),
            Outcome(True, FailureKind.NONE, 5000, 0.81),
        )
    assert router.advise(Task("N", "k", "d", 0.5)).gear is Gear.LOW
    assert router.advise(Task("S", "k", "d", 0.5, security_sensitive=True)).gear is Gear.MAX

    fresh = GearRouter(ProvenanceLog(), memory=router._memory)  # noqa: SLF001
    assert fresh.load() and fresh.advise(Task("N2", "k", "d", 0.5)).gear is Gear.LOW


def test_paired_run_requires_quality() -> None:
    router, _ = make()
    with pytest.raises(ValueError):
        router.record_paired_run(Task("T", "k", "d", 0.5), Outcome(True, FailureKind.NONE, 1), Outcome(True, FailureKind.NONE, 1, 0.9))


def test_brain_c_full_cycle_with_stub_provider() -> None:
    router, log = make()
    script = [
        ModelResponse("a", 500, "stop", {"gate": "compile_error"}),
        ModelResponse("b", 400, "stop", {"gate": "security_flag"}),
        ModelResponse("c", 900, "stop", {"gate": "ok"}),
    ]
    provider = ScriptedStubProvider(script)
    result = BrainCStub(router, StackAlignAgentStub(provider), log).run_task(Task("T", "k", "d", 0.5))
    assert result.delivered and result.attempts == 3 and result.final_gear == "max"
    assert [c.max_tokens for c in provider.calls] == [4096, 1024, 16384]
    assert log.records[-1].event == "brain_c_approval" and log.verify()
    assert router.spend_summary() == {"low": 400, "high": 500, "max": 900}


def test_brain_c_halts_when_attempts_exhausted() -> None:
    router, log = make()
    script = [ModelResponse("x", 10, "stop", {"gate": "test_failure"})] * 3
    result = BrainCStub(router, StackAlignAgentStub(ScriptedStubProvider(script)), log).run_task(Task("T", "k", "d", 0.1))
    assert not result.delivered and result.attempts == 3
    assert log.records[-1].event == "retry_halt"
