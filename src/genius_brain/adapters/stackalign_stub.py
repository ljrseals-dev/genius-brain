"""STUB Brain-L / StackAlign agent. Never executes model output.

Gate results (compile, syntax, security...) are *simulated* via response
metadata["gate"]. In production these come from the StackAlign microVM.
"""

from __future__ import annotations

from dataclasses import dataclass

from genius_brain.domain.models import FailureKind, GearAdvice, Outcome, Task
from genius_brain.ports.model_provider import ModelProvider, ModelRequest

_GATE_MAP = {
    "ok": FailureKind.NONE,
    "compile_error": FailureKind.COMPILE,
    "syntax_error": FailureKind.SYNTAX,
    "test_failure": FailureKind.TEST,
    "security_flag": FailureKind.SECURITY_GATE,
    "timeout": FailureKind.TIMEOUT,
}


@dataclass(frozen=True)
class AgentResult:
    text: str
    outcome: Outcome


class StackAlignAgentStub:
    def __init__(self, provider: ModelProvider, seed: int = 1234) -> None:
        self._provider = provider
        self._seed = seed

    def run(self, task: Task, advice: GearAdvice) -> AgentResult:
        req = ModelRequest(
            prompt=task.description,
            max_tokens=advice.budget.max_tokens,
            temperature=advice.budget.temperature,
            top_p=advice.budget.top_p,
            seed=self._seed + advice.attempt,
        )
        resp = self._provider.complete(req)
        failure = _GATE_MAP.get(str(resp.metadata.get("gate", "")), FailureKind.UNKNOWN)
        quality = resp.metadata.get("quality")
        outcome = Outcome(
            success=failure is FailureKind.NONE,
            failure=failure,
            tokens_spent=resp.tokens_used,
            quality=float(quality) if quality is not None else None,
        )
        return AgentResult(text=resp.text, outcome=outcome)
