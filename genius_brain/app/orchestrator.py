"""Brain-C-side dispatch loop (STUB stand-in for Brain-C's dispatcher).

Calls the pure router for advice, dispatches through a ModelProvider, and applies the
escalation policy on classified failures. It never approves or delivers: approval stays
with Brain-C / the human. Model output is returned to the caller, never logged.
"""

from __future__ import annotations

from dataclasses import dataclass

from genius_brain.app.escalation import escalate
from genius_brain.app.ledger import ProvenanceLedger
from genius_brain.app.sensitivity_map import SensitivityMap
from genius_brain.domain.models import (
    FailureKind,
    FailureSignal,
    GearDecision,
    ProvenanceRecord,
    TaskEnvelope,
)
from genius_brain.domain.router import route_task
from genius_brain.infra.hashing import sha256_of
from genius_brain.ports.memory_layer import KnowledgeMemory
from genius_brain.ports.model_provider import ModelProvider, ProviderError

_NS = "genius_brain"
_KEY = "sensitivity_map"


@dataclass(frozen=True)
class RunResult:
    record: ProvenanceRecord  # final summary record
    text: str | None  # model output for Brain-C only; None if halted
    attempts: int
    final_decision: GearDecision
    succeeded: bool


class Orchestrator:
    def __init__(
        self,
        provider: ModelProvider,
        ledger: ProvenanceLedger,
        sensitivity: SensitivityMap | None = None,
        memory: KnowledgeMemory | None = None,
    ) -> None:
        self._provider = provider
        self._ledger = ledger
        self._sensitivity = sensitivity or SensitivityMap()
        self._memory = memory

    @property
    def ledger(self) -> ProvenanceLedger:
        return self._ledger

    def run(self, env: TaskEnvelope) -> RunResult:
        key = env.feature_key()
        delta = self._sensitivity.delta(key)
        decision = route_task(env, sensitivity_delta=delta)
        self._ledger.append(
            "route_advice",
            env.task_id,
            decision.gear,
            decision.rationale,
            extra={
                "decision": decision.to_dict(),
                "risk_class": env.risk_class.value,
                "token_budget": env.token_budget,
                "feature_key": key,
                "goal_sha256": env.goal_sha256,
                "sensitivity_delta": delta,
            },
        )

        escalations = 0
        attempt = 1
        total_spend = 0
        last_failure: FailureKind | None = None
        text: str | None = None
        succeeded = False

        while True:
            try:
                text, spend = self._provider.complete(env.goal, decision)
            except ProviderError as exc:
                signal = FailureSignal(env.task_id, exc.kind, exc.evidence)
                last_failure = signal.kind
                total_spend += exc.token_spend
                self._ledger.append(
                    "attempt_outcome",
                    env.task_id,
                    decision.gear,
                    failure_kind=signal.kind,
                    outcome="failure",
                    token_spend=exc.token_spend,
                    extra={"attempt": attempt, "evidence_sha256": sha256_of(signal.evidence)},
                )
                nxt = escalate(decision, signal.kind, escalations)
                if nxt is None:
                    self._ledger.append(
                        "retry_halt",
                        env.task_id,
                        decision.gear,
                        f"no further escalation after {signal.kind.value}; hand back to Brain-C",
                        failure_kind=signal.kind,
                        extra={"attempt": attempt, "escalations": escalations},
                    )
                    break
                self._ledger.append(
                    "gear_change",
                    env.task_id,
                    nxt.gear,
                    nxt.rationale,
                    failure_kind=signal.kind,
                    extra={
                        "from_gear": decision.gear.value,
                        "to_gear": nxt.gear.value,
                        "escalation_count": escalations + 1,
                        "decision": nxt.to_dict(),
                    },
                )
                decision = nxt
                escalations += 1
                attempt += 1
                continue
            total_spend += spend
            succeeded = True
            self._ledger.append(
                "attempt_outcome",
                env.task_id,
                decision.gear,
                outcome="success",
                token_spend=spend,
                extra={"attempt": attempt},
            )
            break

        summary = self._ledger.append(
            "task_summary",
            env.task_id,
            decision.gear,
            decision.rationale,
            failure_kind=last_failure,
            outcome="success" if succeeded else "halted",
            token_spend=total_spend,
            extra={"attempts": attempt, "escalations": escalations, "budget_risk": decision.budget_risk},
        )
        return RunResult(summary, text if succeeded else None, attempt, decision, succeeded)

    def record_paired_run(self, env: TaskEnvelope, low_score: float, max_score: float) -> None:
        """Brain-C's evaluator supplies scores from paired low/max runs of the same task."""
        key = env.feature_key()
        self._sensitivity.record_pair(key, low_score, max_score)
        self._ledger.append(
            "sensitivity_update",
            env.task_id,
            extra={
                "feature_key": key,
                "low_score": low_score,
                "max_score": max_score,
                "pairs": self._sensitivity.pairs(key),
            },
        )
        if self._memory is not None:
            self._memory.put(_NS, _KEY, self._sensitivity.snapshot())

    def load_sensitivity(self) -> bool:
        if self._memory is None:
            return False
        snap = self._memory.get(_NS, _KEY)
        if snap is None:
            return False
        self._sensitivity = SensitivityMap.from_snapshot(snap)
        return True
