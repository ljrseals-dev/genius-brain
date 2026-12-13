from genius_brain.domain.models import Gear
from genius_brain.domain.sensitivity import SensitivityMap


def feed(m: SensitivityMap, n: int, low: float, mx: float, c: float = 0.5, kind: str = "k") -> None:
    for _ in range(n):
        m.record(kind, c, low, mx, 1000, 9000)


def test_no_prediction_below_min_samples() -> None:
    m = SensitivityMap(min_samples=3)
    feed(m, 2, 0.5, 0.9)
    assert m.predict("k", 0.5) is None


def test_gain_maps_to_gear() -> None:
    cases = [(0.80, 0.82, Gear.LOW), (0.60, 0.70, Gear.HIGH), (0.40, 0.85, Gear.MAX)]
    for low, mx, expected in cases:
        m = SensitivityMap()
        feed(m, 3, low, mx)
        pred = m.predict("k", 0.5)
        assert pred is not None and pred.gear is expected and pred.samples == 3
        assert pred.mean_extra_tokens == 8000


def test_kinds_and_buckets_are_isolated() -> None:
    m = SensitivityMap()
    feed(m, 3, 0.4, 0.9, c=0.9)
    assert m.predict("k", 0.1) is None
    assert m.predict("other", 0.9) is None
    assert m.predict("k", 0.95) is not None


def test_snapshot_roundtrip_is_equivalent() -> None:
    m = SensitivityMap()
    feed(m, 4, 0.3, 0.8)
    clone = SensitivityMap.from_snapshot(m.snapshot())
    assert clone.snapshot() == m.snapshot()
    assert clone.predict("k", 0.5) == m.predict("k", 0.5)


def test_negative_gain_predicts_low() -> None:
    m = SensitivityMap()
    feed(m, 3, 0.9, 0.7)
    pred = m.predict("k", 0.5)
    assert pred is not None and pred.gear is Gear.LOW
