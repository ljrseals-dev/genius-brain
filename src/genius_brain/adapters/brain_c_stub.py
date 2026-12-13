"""STUB Brain-C. Holds authority: plans, dispatches, approves. The router only advises."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from genius_brain.adapters.stackalign_stub import StackAlignAgentStub
from genius_brain.domain.models import GearAdvice, RetryAction, Task
from genius_brain.infra.provenance import ProvEvent, ProvenanceLog
from genius_brain.router import GearRouter


@dataclass(frozen=True)
class CycleResult:
    delivered: bool
    attempts: int
    final_gear: str


class BrainCStub:
    def __init__(
        self,
        router: GearRouter,
        agent: StackAlignAgentStub,
        log: ProvenanceLog,
        human_approval: Callable[[Task], bool] = lambda _t: True,  # STUB approval
    ) -> None:
        self._router = router
        self._agent = agent
        self._log = log
        self._approve = human_approval

    def run_task(self, task: Task) -> CycleResult:
        advice: GearAdvice = self._router.advise(task)  # advisory; Brain-C may override
        while True:
            result = self._agent.run(task, advice)
            self._router.record_outcome(task, advice, result.outcome)
            if result.outcome.success:
                approved = self._approve(task)  # authority stays with Brain-C / human
                self._log.append(
                    ProvEvent.BRAIN_C_APPROVAL,
                    task.task_id,
                    {"approved": approved, "attempt": advice.attempt, "gear": advice.gear.value},
                )
                return CycleResult(approved, advice.attempt, advice.gear.value)
            decision = self._router.advise_retry(task, advice, result.outcome.failure)
            if decision.action is RetryAction.HALT or decision.advice is None:
                return CycleResult(False, advice.attempt, advice.gear.value)
            advice = decision.advice
