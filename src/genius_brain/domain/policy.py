"""Gear selection and escalation policy. Pure functions."""

from __future__ import annotations

from dataclasses import dataclass

from genius_brain.domain.models import FailureKind, Gear, RetryAction, Task


@dataclass(frozen=True)
class PolicyConfig:
    high_threshold: float = 0.35
    max_threshold: float = 0.75
    max_attempts: int = 3

    def __post_init__(self) -> None:
        if not 0.0 <= self.high_threshold < self.max_threshold <= 1.0:
            raise ValueError("need 0 <= high_threshold < max_threshold <= 1")
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")


@dataclass(frozen=True)
class Selection:
    gear: Gear
    source: str
    rationale: str


@dataclass(frozen=True)
class EscalationStep:
    action: RetryAction
    next_gear: Gear | None
    reason: str


def select_gear(task: Task, predicted: Gear | None, config: PolicyConfig) -> Selection:
    """Precedence: security policy > sensitivity-map prediction > complexity heuristic."""
    if task.security_sensitive:
        return Selection(Gear.MAX, "security_policy", "task flagged security-sensitive")
    if predicted is not None:
        return Selection(predicted, "sensitivity_map", "predicted from paired low/max runs")
    if task.complexity >= config.max_threshold:
        return Selection(Gear.MAX, "heuristic", f"complexity {task.complexity:.2f} >= {config.max_threshold}")
    if task.complexity >= config.high_threshold:
        return Selection(Gear.HIGH, "heuristic", f"complexity {task.complexity:.2f} >= {config.high_threshold}")
    return Selection(Gear.LOW, "heuristic", f"complexity {task.complexity:.2f} below {config.high_threshold}")


def escalate(current: Gear, failure: FailureKind, attempt: int, config: PolicyConfig) -> EscalationStep:
    """Adaptive effort on retry.

    compile/syntax failure -> lower gear (shallow error, iterate cheaply)
    security gate flag     -> raise to max (halt if already at max)
    test failure / unknown -> raise one gear
    timeout                -> lower one gear (smaller budget finishes sooner)
    """
    if failure is FailureKind.NONE:
        raise ValueError("nothing to escalate: failure is NONE")
    if failure is FailureKind.SECURITY_GATE and current is Gear.MAX:
        return EscalationStep(RetryAction.HALT, None, "security flag persists at max gear; defer to Brain-C")
    if attempt >= config.max_attempts:
        return EscalationStep(RetryAction.HALT, None, f"max_attempts ({config.max_attempts}) reached")
    if failure is FailureKind.SECURITY_GATE:
        return EscalationStep(RetryAction.RETRY, Gear.MAX, "security gate flag: raise to max")
    if failure in (FailureKind.COMPILE, FailureKind.SYNTAX):
        return EscalationStep(RetryAction.RETRY, current.lowered(), f"{failure.value}: lower gear")
    if failure is FailureKind.TIMEOUT:
        return EscalationStep(RetryAction.RETRY, current.lowered(), "timeout: lower gear")
    return EscalationStep(RetryAction.RETRY, current.raised(), f"{failure.value}: raise gear")
