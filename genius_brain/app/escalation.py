from __future__ import annotations

from genius_brain.domain.gears import GEAR_PROFILES, Gear, gear_rank
from genius_brain.domain.models import FailureKind, GearDecision

MAX_ESCALATIONS = 3


def escalate(decision: GearDecision, kind: FailureKind, escalation_count: int) -> GearDecision | None:
    """Return the next advisory GearDecision, or None to halt and hand back to Brain-C.

    SYNTAX/COMPILE -> low; TEST_FAILURE -> at least high; SECURITY_FLAG -> max
    (halt if already at max: more effort will not clear a security gate);
    TIMEOUT/LENGTH_LIMIT -> low + budget_risk. Capped at MAX_ESCALATIONS.
    """
    if escalation_count >= MAX_ESCALATIONS:
        return None
    if kind is FailureKind.SECURITY_FLAG and decision.gear is Gear.MAX:
        return None

    if kind in (FailureKind.SYNTAX, FailureKind.COMPILE):
        target = Gear.LOW
    elif kind is FailureKind.TEST_FAILURE:
        target = decision.gear if gear_rank(decision.gear) >= gear_rank(Gear.HIGH) else Gear.HIGH
    elif kind is FailureKind.SECURITY_FLAG:
        target = Gear.MAX
    else:  # TIMEOUT, LENGTH_LIMIT
        target = Gear.LOW

    profile = GEAR_PROFILES[target]
    max_tokens = min(int(profile["max_tokens"]), decision.budget_cap)
    clamped = max_tokens < int(profile["max_tokens"])
    return GearDecision(
        task_id=decision.task_id,
        gear=target,
        rationale=f"escalation:{kind.value} -> {target.value}",
        max_tokens=max_tokens,
        temperature=float(profile["temperature"]),
        top_p=float(profile["top_p"]),
        budget_risk=decision.budget_risk or clamped or kind in (FailureKind.TIMEOUT, FailureKind.LENGTH_LIMIT),
        escalation_policy_id=decision.escalation_policy_id,
        budget_cap=decision.budget_cap,
    )
