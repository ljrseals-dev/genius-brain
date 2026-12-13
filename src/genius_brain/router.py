"""GearRouter: advisory service. It decides nothing final, approves nothing, delivers nothing."""

from __future__ import annotations

from typing import Any

from genius_brain.domain.models import (
    GEAR_BUDGETS,
    FailureKind,
    Gear,
    GearAdvice,
    Outcome,
    RetryAction,
    RetryDecision,
    Task,
)
from genius_brain.domain.policy import PolicyConfig, escalate, select_gear
from genius_brain.domain.sensitivity import SensitivityMap
from genius_brain.infra.provenance import ProvEvent, ProvenanceLog
from genius_brain.ports.memory_layer import KnowledgeMemory

_NAMESPACE = "genius_brain"
_MAP_KEY = "sensitivity_map"


class GearRouter:
    def __init__(
        self,
        log: ProvenanceLog,
        sensitivity: SensitivityMap | None = None,
        config: PolicyConfig | None = None,
        memory: KnowledgeMemory | None = None,
    ) -> None:
        self._log = log
        self._sens = sensitivity or SensitivityMap()
        self._cfg = config or PolicyConfig()
        self._memory = memory

    # -- advise -----------------------------------------------------------
    def advise(self, task: Task, attempt: int = 1) -> GearAdvice:
        if attempt < 1:
            raise ValueError("attempt must be >= 1")
        prediction = self._sens.predict(task.kind, task.complexity)
        sel = select_gear(task, prediction.gear if prediction else None, self._cfg)
        advice = self._make(task, attempt, sel.gear, sel.source, sel.rationale)
        payload: dict[str, Any] = {"task": self._meta(task), "advice": advice.to_dict()}
        if prediction is not None:
            payload["sensitivity_prediction"] = prediction.to_dict()
        self._log.append(ProvEvent.ROUTE_ADVICE, task.task_id, payload)
        return advice

    def record_outcome(self, task: Task, advice: GearAdvice, outcome: Outcome) -> None:
        self._log.append(
            ProvEvent.OUTCOME,
            task.task_id,
            {
                "attempt": advice.attempt,
                "gear": advice.gear.value,
                "max_tokens": advice.budget.max_tokens,
                "tokens_spent": outcome.tokens_spent,
                "success": outcome.success,
                "failure": outcome.failure.value,
                "quality": outcome.quality,
            },
        )

    def advise_retry(self, task: Task, prev: GearAdvice, failure: FailureKind) -> RetryDecision:
        step = escalate(prev.gear, failure, prev.attempt, self._cfg)
        if step.action is RetryAction.HALT or step.next_gear is None:
            self._log.append(
                ProvEvent.RETRY_HALT,
                task.task_id,
                {
                    "from_gear": prev.gear.value,
                    "failure": failure.value,
                    "attempt": prev.attempt,
                    "reason": step.reason,
                },
            )
            return RetryDecision(RetryAction.HALT, None, step.reason)
        advice = self._make(task, prev.attempt + 1, step.next_gear, "escalation", step.reason)
        self._log.append(
            ProvEvent.GEAR_CHANGE,
            task.task_id,
            {
                "from_gear": prev.gear.value,
                "to_gear": advice.gear.value,
                "changed": advice.gear is not prev.gear,
                "failure": failure.value,
                "advice": advice.to_dict(),
            },
        )
        return RetryDecision(RetryAction.RETRY, advice, step.reason)

    # -- sensitivity map --------------------------------------------------
    def record_paired_run(self, task: Task, low: Outcome, max_run: Outcome) -> None:
        if low.quality is None or max_run.quality is None:
            raise ValueError("paired runs need quality scores on both outcomes")
        self._sens.record(
            task.kind, task.complexity, low.quality, max_run.quality, low.tokens_spent, max_run.tokens_spent
        )
        self._log.append(
            ProvEvent.SENSITIVITY_UPDATE,
            task.task_id,
            {
                "task_kind": task.kind,
                "complexity": task.complexity,
                "low_quality": low.quality,
                "max_quality": max_run.quality,
                "spend_low": low.tokens_spent,
                "spend_max": max_run.tokens_spent,
            },
        )
        self.persist()

    def persist(self) -> None:
        if self._memory is not None:
            self._memory.put(_NAMESPACE, _MAP_KEY, self._sens.snapshot())

    def load(self) -> bool:
        if self._memory is None:
            return False
        snap = self._memory.get(_NAMESPACE, _MAP_KEY)
        if snap is None:
            return False
        self._sens = SensitivityMap.from_snapshot(snap)
        return True

    # -- reporting --------------------------------------------------------
    def spend_summary(self) -> dict[str, int]:
        totals = {g.value: 0 for g in Gear}
        for rec in self._log.records:
            if rec.event == ProvEvent.OUTCOME.value:
                totals[str(rec.payload["gear"])] += int(rec.payload["tokens_spent"])
        return totals

    # -- helpers ----------------------------------------------------------
    @staticmethod
    def _make(task: Task, attempt: int, gear: Gear, source: str, why: str) -> GearAdvice:
        return GearAdvice(task.task_id, attempt, gear, GEAR_BUDGETS[gear], source, why)

    @staticmethod
    def _meta(task: Task) -> dict[str, Any]:
        # Description text is replaced by its SHA-256 so prompts never reach the log.
        return {
            "kind": task.kind,
            "complexity": task.complexity,
            "security_sensitive": task.security_sensitive,
            "tags": list(task.tags),
            "description_sha256": task.description_sha256,
        }
