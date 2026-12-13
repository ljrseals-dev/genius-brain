from genius_brain.app.escalation import MAX_ESCALATIONS, escalate
from genius_brain.domain.gears import Gear
from genius_brain.domain.models import FailureKind, GearDecision


def _d(gear: Gear, cap: int = 8192) -> GearDecision:
    return GearDecision("t", gear, "r", 4000, 0.1, budget_cap=cap)


def test_security_escalates_to_max() -> None:
    out = escalate(_d(Gear.HIGH), FailureKind.SECURITY_FLAG, 0)
    assert out is not None and out.gear is Gear.MAX and out.max_tokens == 8192


def test_security_at_max_halts() -> None:
    assert escalate(_d(Gear.MAX), FailureKind.SECURITY_FLAG, 0) is None


def test_compile_and_syntax_downgrade_to_low() -> None:
    for kind in (FailureKind.COMPILE, FailureKind.SYNTAX):
        out = escalate(_d(Gear.HIGH), kind, 0)
        assert out is not None and out.gear is Gear.LOW and out.max_tokens == 3000


def test_compile_at_low_still_retries() -> None:
    out = escalate(_d(Gear.LOW), FailureKind.COMPILE, 0)
    assert out is not None and out.gear is Gear.LOW


def test_test_failure_is_at_least_high() -> None:
    low = escalate(_d(Gear.LOW), FailureKind.TEST_FAILURE, 0)
    mx = escalate(_d(Gear.MAX), FailureKind.TEST_FAILURE, 0)
    assert low is not None and low.gear is Gear.HIGH
    assert mx is not None and mx.gear is Gear.MAX


def test_timeout_goes_low_and_flags_budget_risk() -> None:
    out = escalate(_d(Gear.HIGH), FailureKind.TIMEOUT, 0)
    assert out is not None and out.gear is Gear.LOW and out.budget_risk is True


def test_escalation_reclamps_to_budget_cap() -> None:
    out = escalate(_d(Gear.LOW, cap=2000), FailureKind.SECURITY_FLAG, 0)
    assert out is not None and out.max_tokens == 2000 and out.budget_risk is True


def test_cap_reached() -> None:
    assert escalate(_d(Gear.HIGH), FailureKind.TEST_FAILURE, MAX_ESCALATIONS) is None
