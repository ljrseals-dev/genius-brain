import json

from genius_brain.adapters.in_memory_knowledge import InMemoryKnowledgeMemory
from genius_brain.adapters.in_memory_provenance_store import InMemoryProvenanceStore
from genius_brain.adapters.stub_model_provider import StubModelProvider
from genius_brain.app.ledger import ProvenanceLedger
from genius_brain.app.orchestrator import Orchestrator
from genius_brain.domain.gears import Gear
from genius_brain.domain.models import FailureKind, RiskClass, TaskEnvelope


def _make(script, memory=None):  # type: ignore[no-untyped-def]
    store = InMemoryProvenanceStore()
    ledger = ProvenanceLedger(store, clock=lambda: "2026-01-01T00:00:00Z")
    provider = StubModelProvider(script)
    return Orchestrator(provider, ledger, memory=memory), provider, ledger


def _env(goal: str = "do it", risk: RiskClass = RiskClass.REASONING, budget: int = 8192) -> TaskEnvelope:
    return TaskEnvelope("t1", goal, risk, budget, features=("f:x",))


def test_clean_success_has_no_escalation() -> None:
    orch, _, ledger = _make([])
    res = orch.run(_env())
    assert res.succeeded and res.attempts == 1 and res.text is not None
    assert [r.event for r in ledger.records()] == ["route_advice", "attempt_outcome", "task_summary"]
    assert ledger.verify()


def test_compile_then_security_then_success_logs_every_gear_change() -> None:
    orch, provider, ledger = _make([FailureKind.COMPILE, FailureKind.SECURITY_FLAG, None])
    res = orch.run(_env())
    assert res.succeeded and res.final_decision.gear is Gear.MAX
    assert [d.gear for d in provider.calls] == [Gear.HIGH, Gear.LOW, Gear.MAX]
    changes = [r for r in ledger.records() if r.event == "gear_change"]
    assert [(c.extra["from_gear"], c.extra["to_gear"]) for c in changes] == [("high", "low"), ("low", "max")]
    assert res.record.token_spend == sum(r.token_spend for r in ledger.records() if r.event == "attempt_outcome")
    assert ledger.verify()


def test_security_flag_at_max_halts_without_text() -> None:
    orch, _, ledger = _make([FailureKind.SECURITY_FLAG])
    res = orch.run(_env(risk=RiskClass.SECURITY))
    assert not res.succeeded and res.text is None
    assert [r.event for r in ledger.records()][-2:] == ["retry_halt", "task_summary"]
    assert res.record.outcome == "halted"


def test_escalation_cap_halts() -> None:
    orch, provider, _ = _make([FailureKind.TEST_FAILURE] * 10)
    res = orch.run(_env())
    assert not res.succeeded and len(provider.calls) == 4  # 1 + MAX_ESCALATIONS retries


def test_goal_text_and_secrets_never_logged() -> None:
    orch, _, ledger = _make([FailureKind.COMPILE, None])
    env = TaskEnvelope("t1", "TOP-SECRET-GOAL api_key=sk-123", RiskClass.REASONING, 8192)
    orch.run(env)
    blob = json.dumps([r.to_dict() for r in ledger.records()])
    assert "TOP-SECRET-GOAL" not in blob and "sk-123" not in blob and "STUB simulated" not in blob
    assert env.goal_sha256 in blob and '"max_tokens"' in blob


def test_paired_runs_change_future_routing_and_persist() -> None:
    mem = InMemoryKnowledgeMemory()
    orch, _, _ = _make([], memory=mem)
    env = _env()
    for _ in range(3):
        orch.record_paired_run(env, 0.5, 0.9)
    assert orch.run(env).final_decision.gear is Gear.MAX

    orch2, _, _ = _make([], memory=mem)
    assert orch2.load_sensitivity() and orch2.run(env).final_decision.gear is Gear.MAX


def test_orchestrator_has_no_approval_surface() -> None:
    orch, _, _ = _make([])
    assert not any(hasattr(orch, n) for n in ("approve", "deliver", "execute"))
