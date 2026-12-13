from __future__ import annotations

from genius_brain.domain.gears import GEAR_PROFILES, Gear
from genius_brain.domain.models import GearDecision, RiskClass, TaskEnvelope

_HIGH_RISK = {RiskClass.SECURITY, RiskClass.POLICY, RiskClass.CROSS_REPO_REFACTOR}
_LIGHT = {RiskClass.EXTRACTION, RiskClass.FORMATTING}
_TIGHT_BUDGET = 4000
_DELTA_MAX = 0.30  # max gear clearly beats low
_DELTA_HIGH = 0.15  # gear-sensitive
_DELTA_LOW = 0.05  # gear-insensitive: low suffices


def route_task(env: TaskEnvelope, *, sensitivity_delta: float | None = None) -> GearDecision:
    """Pure, deterministic routing logic. Advisory only; Brain-C may override."""
    gear: Gear
    rationale_parts: list[str] = []
    budget_risk = False

    if env.risk_class in _HIGH_RISK:
        gear = Gear.MAX
        rationale_parts.append(f"risk_class={env.risk_class.value} requires max")
    elif sensitivity_delta is not None and sensitivity_delta >= _DELTA_MAX:
        gear = Gear.MAX
        rationale_parts.append(f"very gear-sensitive task (delta={sensitivity_delta:.2f})")
    elif sensitivity_delta is not None and sensitivity_delta >= _DELTA_HIGH:
        gear = Gear.HIGH
        rationale_parts.append(f"gear-sensitive task (delta={sensitivity_delta:.2f})")
    elif sensitivity_delta is not None and sensitivity_delta < _DELTA_LOW:
        gear = Gear.LOW
        rationale_parts.append(f"gear-insensitive task (delta={sensitivity_delta:.2f})")
    elif env.risk_class in _LIGHT and env.token_budget < _TIGHT_BUDGET:
        gear = Gear.LOW
        rationale_parts.append("light task under tight budget")
    elif env.risk_class == RiskClass.REASONING and env.token_budget < _TIGHT_BUDGET:
        gear = Gear.LOW
        budget_risk = True
        rationale_parts.append("reasoning task under tight budget; low to avoid high-effort penalty")
    else:
        gear = Gear.HIGH
        rationale_parts.append("default high")

    profile = GEAR_PROFILES[gear]
    max_tokens = int(profile["max_tokens"])
    if max_tokens > env.token_budget:
        max_tokens = env.token_budget  # never exceed caller budget
        budget_risk = True
        rationale_parts.append(f"clamped to budget={env.token_budget}")

    return GearDecision(
        task_id=env.task_id,
        gear=gear,
        rationale="; ".join(rationale_parts),
        max_tokens=max_tokens,
        temperature=float(profile["temperature"]),
        top_p=float(profile["top_p"]),
        budget_risk=budget_risk,
        budget_cap=env.token_budget,
    )
