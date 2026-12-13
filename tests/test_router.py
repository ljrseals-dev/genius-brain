from genius_brain.domain.gears import Gear
from genius_brain.domain.models import RiskClass, TaskEnvelope
from genius_brain.domain.router import route_task


def _env(risk: RiskClass, budget: int = 8000, features: tuple[str, ...] = ()) -> TaskEnvelope:
    return TaskEnvelope(
        task_id="t1", goal="do thing", risk_class=risk, token_budget=budget, features=features
    )


def test_security_routes_to_max() -> None:
    assert route_task(_env(RiskClass.SECURITY)).gear is Gear.MAX


def test_light_tight_budget_routes_to_low() -> None:
    assert route_task(_env(RiskClass.EXTRACTION, 2000)).gear is Gear.LOW


def test_reasoning_tight_budget_flags_risk() -> None:
    d = route_task(_env(RiskClass.REASONING, 2000))
    assert d.gear is Gear.LOW and d.budget_risk is True


def test_default_high() -> None:
    assert route_task(_env(RiskClass.REASONING, 8000)).gear is Gear.HIGH


def test_clamped_to_budget() -> None:
    d = route_task(_env(RiskClass.POLICY, 1000))
    assert d.max_tokens <= 1000 and d.budget_risk is True


def test_clamp_never_exceeds_tiny_budget() -> None:
    assert route_task(_env(RiskClass.POLICY, 100)).max_tokens == 100


def test_sensitivity_delta_moves_gear() -> None:
    assert route_task(_env(RiskClass.REASONING), sensitivity_delta=0.40).gear is Gear.MAX
    assert route_task(_env(RiskClass.REASONING), sensitivity_delta=0.20).gear is Gear.HIGH
    assert route_task(_env(RiskClass.REASONING), sensitivity_delta=0.01).gear is Gear.LOW


def test_high_risk_ignores_insensitive_delta() -> None:
    assert route_task(_env(RiskClass.SECURITY), sensitivity_delta=0.0).gear is Gear.MAX


def test_router_is_deterministic_and_advisory() -> None:
    a, b = route_task(_env(RiskClass.REASONING)), route_task(_env(RiskClass.REASONING))
    assert a == b and a.advisory is True


def test_invalid_envelope() -> None:
    import pytest

    with pytest.raises(ValueError):
        TaskEnvelope("t", "g", RiskClass.REASONING, 0)
