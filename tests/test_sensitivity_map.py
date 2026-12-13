from genius_brain.app.sensitivity_map import SensitivityMap


def test_delta_none_when_incomplete() -> None:
    m = SensitivityMap(min_pairs=1)
    m.record("k", "low", 0.4)
    assert m.delta("k") is None


def test_delta_computed() -> None:
    m = SensitivityMap(min_pairs=1)
    m.record("k", "low", 0.4)
    m.record("k", "max", 0.7)
    assert abs((m.delta("k") or 0) - 0.3) < 1e-9


def test_needs_min_pairs_before_predicting() -> None:
    m = SensitivityMap(min_pairs=3)
    m.record_pair("k", 0.4, 0.8)
    m.record_pair("k", 0.4, 0.8)
    assert m.delta("k") is None
    m.record_pair("k", 0.4, 0.8)
    assert abs((m.delta("k") or 0) - 0.4) < 1e-9


def test_keys_isolated_and_high_ignored() -> None:
    m = SensitivityMap(min_pairs=1)
    m.record("a", "high", 0.9)
    m.record_pair("b", 0.1, 0.2)
    assert m.delta("a") is None and m.pairs("a") == 0 and m.delta("c") is None


def test_snapshot_roundtrip() -> None:
    m = SensitivityMap(min_pairs=2)
    m.record_pair("k", 0.3, 0.7)
    m.record_pair("k", 0.5, 0.9)
    clone = SensitivityMap.from_snapshot(m.snapshot())
    assert clone.snapshot() == m.snapshot() and clone.delta("k") == m.delta("k")


def test_score_validated() -> None:
    import pytest

    with pytest.raises(ValueError):
        SensitivityMap().record("k", "low", 1.5)
