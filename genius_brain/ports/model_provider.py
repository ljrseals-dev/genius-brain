from __future__ import annotations

from typing import Protocol

from genius_brain.domain.models import FailureKind, GearDecision


class ProviderError(Exception):
    """Typed failure from a provider / StackAlign gate. Carries the failure kind."""

    def __init__(self, kind: FailureKind, evidence: str = "", token_spend: int = 0) -> None:
        super().__init__(kind.value)
        self.kind = kind
        self.evidence = evidence
        self.token_spend = token_spend


class ModelProvider(Protocol):
    def complete(self, prompt: str, decision: GearDecision) -> tuple[str, int]:
        """Return (text, token_spend). Raise ProviderError on a classified failure."""
