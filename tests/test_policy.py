import pytest

from genius_brain.domain.models import FailureKind, Gear, RetryAction, Task
from genius_brain.domain.policy import PolicyConfig, escalate, select_gear

CFG = PolicyConfig()


def t(c: float, sec: bool = False) -> Task:
    return Task("t", "k", "d", complexity=c, security_sensitive=sec)


@pytest.mark.parametrize(
    "c,gear", [(0.0, Gear.LOW), (0.34, Gear.LOW), (0.35, Gear.HIGH), (0.74, Gear.HIGH), (0.75, Gear.MAX), (1.0, Gear.MAX)]
)
def test_heuristic_thresholds(c: float, gear: Gear) -> None:
    sel = select_gear(t(c), None, CFG)
    assert sel.gear is gear and sel.source == "heuristic"


def test_security_overrides_prediction_and_heuristic() -> None:
    sel = select_gear(t(0.0, sec=True), Gear.LOW, CFG)
    assert sel.gear is Gear.MAX and sel.source == "security_policy"


def test_prediction_beats_heuristic() -> None:
    sel = select_gear(t(0.9), Gear.LOW, CFG)
    assert sel.gear is Gear.LOW and sel.source == "sensitivity_map"


def test_invalid_task_and_config() -> None:
    with pytest.raises(ValueError):
        Task("t", "k", "d", complexity=1.5)
    with pytest.raises(ValueError):
        PolicyConfig(high_threshold=0.9, max_threshold=0.5)


@pytest.mark.parametrize("failure", [FailureKind.COMPILE, FailureKind.SYNTAX])
def test_compile_syntax_lowers_gear(failure: FailureKind) -> None:
    assert escalate(Gear.MAX, failure, 1, CFG).next_gear is Gear.HIGH
    assert escalate(Gear.HIGH, failure, 1, CFG).next_gear is Gear.LOW
    assert escalate(Gear.LOW, failure, 1, CFG).next_gear is Gear.LOW  # floor


def test_security_flag_raises_to_max_from_any_gear() -> None:
    for g in (Gear.LOW, Gear.HIGH):
        step = escalate(g, FailureKind.SECURITY_GATE, 1, CFG)
        assert step.action is RetryAction.RETRY and step.next_gear is Gear.MAX


def test_security_flag_at_max_halts() -> None:
    assert escalate(Gear.MAX, FailureKind.SECURITY_GATE, 1, CFG).action is RetryAction.HALT


def test_test_failure_raises_and_timeout_lowers() -> None:
    assert escalate(Gear.LOW, FailureKind.TEST, 1, CFG).next_gear is Gear.HIGH
    assert escalate(Gear.HIGH, FailureKind.TIMEOUT, 1, CFG).next_gear is Gear.LOW


def test_max_attempts_halts() -> None:
    step = escalate(Gear.LOW, FailureKind.COMPILE, CFG.max_attempts, CFG)
    assert step.action is RetryAction.HALT and step.next_gear is None


def test_none_failure_rejected() -> None:
    with pytest.raises(ValueError):
        escalate(Gear.LOW, FailureKind.NONE, 1, CFG)
