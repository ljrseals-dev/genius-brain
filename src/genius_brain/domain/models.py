"""Pure domain models. No I/O, no clocks, no randomness."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping


class Gear(str, Enum):
    """Reasoning gear (Minico M2 three-gear semantics, see ASSUMPTIONS.md)."""

    LOW = "low"
    HIGH = "high"
    MAX = "max"

    @property
    def rank(self) -> int:
        return _GEAR_ORDER.index(self)

    def raised(self) -> Gear:
        return _GEAR_ORDER[min(self.rank + 1, len(_GEAR_ORDER) - 1)]

    def lowered(self) -> Gear:
        return _GEAR_ORDER[max(self.rank - 1, 0)]


_GEAR_ORDER: tuple[Gear, ...] = (Gear.LOW, Gear.HIGH, Gear.MAX)


@dataclass(frozen=True)
class GearBudget:
    """'Effort' = a max-token budget + sampling hint. Not a different model."""

    max_tokens: int
    temperature: float
    top_p: float


# Default budgets are ASSUMPTIONS (tunable); they are hints, not guarantees.
GEAR_BUDGETS: Mapping[Gear, GearBudget] = MappingProxyType(
    {
        Gear.LOW: GearBudget(max_tokens=1024, temperature=0.2, top_p=0.90),
        Gear.HIGH: GearBudget(max_tokens=4096, temperature=0.4, top_p=0.95),
        Gear.MAX: GearBudget(max_tokens=16384, temperature=0.7, top_p=0.98),
    }
)


class FailureKind(str, Enum):
    NONE = "none"
    COMPILE = "compile_failure"
    SYNTAX = "syntax_failure"
    TEST = "test_failure"
    SECURITY_GATE = "security_gate_flag"
    TIMEOUT = "timeout"
    UNKNOWN = "unknown"


class RetryAction(str, Enum):
    RETRY = "retry"
    HALT = "halt_for_brain_c"


@dataclass(frozen=True)
class Task:
    task_id: str
    kind: str
    description: str
    complexity: float  # 0.0 (trivial) .. 1.0 (very hard); supplied by Brain-C
    security_sensitive: bool = False
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.task_id:
            raise ValueError("task_id must be non-empty")
        if not self.kind:
            raise ValueError("kind must be non-empty")
        if not 0.0 <= self.complexity <= 1.0:
            raise ValueError("complexity must be within [0, 1]")

    @property
    def description_sha256(self) -> str:
        """Fingerprint stands in for the text so prompts never enter the log."""
        return hashlib.sha256(self.description.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class GearAdvice:
    """ADVISORY ONLY. Brain-C may follow, override, or ignore it."""

    task_id: str
    attempt: int
    gear: Gear
    budget: GearBudget
    source: str  # security_policy | sensitivity_map | heuristic | escalation
    rationale: str
    advisory: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "attempt": self.attempt,
            "gear": self.gear.value,
            "max_tokens": self.budget.max_tokens,
            "temperature": self.budget.temperature,
            "top_p": self.budget.top_p,
            "source": self.source,
            "rationale": self.rationale,
            "advisory": self.advisory,
        }


@dataclass(frozen=True)
class Outcome:
    success: bool
    failure: FailureKind
    tokens_spent: int
    quality: float | None = None  # 0..1 score from Brain-C's evaluator, if any

    def __post_init__(self) -> None:
        if self.tokens_spent < 0:
            raise ValueError("tokens_spent must be >= 0")
        if self.quality is not None and not 0.0 <= self.quality <= 1.0:
            raise ValueError("quality must be within [0, 1]")
        if self.success and self.failure is not FailureKind.NONE:
            raise ValueError("successful outcome cannot carry a failure kind")
        if not self.success and self.failure is FailureKind.NONE:
            raise ValueError("failed outcome needs a failure kind")


@dataclass(frozen=True)
class RetryDecision:
    action: RetryAction
    advice: GearAdvice | None
    reason: str
