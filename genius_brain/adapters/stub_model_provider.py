from __future__ import annotations

from typing import Sequence

from genius_brain.domain.models import FailureKind, GearDecision
from genius_brain.ports.model_provider import ProviderError


class StubModelProvider:
    """STUB: deterministic, no network. Replace with real Minico/DeepSeek adapter.

    `script` lists the outcome of each successive call: a FailureKind raises a
    ProviderError of that kind (simulating a StackAlign gate result); None or an
    exhausted script succeeds. Model output is never executed.
    """

    def __init__(self, script: Sequence[FailureKind | None] = ()) -> None:
        self._script = list(script)
        self.calls: list[GearDecision] = []

    def complete(self, prompt: str, decision: GearDecision) -> tuple[str, int]:
        self.calls.append(decision)
        step = self._script.pop(0) if self._script else None
        if step is not None:
            raise ProviderError(step, evidence=f"STUB simulated {step.value}", token_spend=min(decision.max_tokens, 256))
        return f"[stub:{decision.gear.value}] {prompt[:40]}", min(decision.max_tokens, 512)
