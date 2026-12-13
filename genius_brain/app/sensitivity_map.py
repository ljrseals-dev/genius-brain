from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SensitivityEntry:
    low_scores: list[float] = field(default_factory=list)
    max_scores: list[float] = field(default_factory=list)

    def pairs(self) -> int:
        return min(len(self.low_scores), len(self.max_scores))

    def delta(self) -> float | None:
        if not self.low_scores or not self.max_scores:
            return None
        return (sum(self.max_scores) / len(self.max_scores)) - (
            sum(self.low_scores) / len(self.low_scores)
        )


class SensitivityMap:
    """Paired low/max outcomes per feature key -> predicted gear sensitivity.

    Scores (0..1) must come from Brain-C's evaluator. delta() stays None until
    `min_pairs` paired observations exist, so the router never guesses from one run.
    """

    def __init__(self, min_pairs: int = 3) -> None:
        if min_pairs < 1:
            raise ValueError("min_pairs must be >= 1")
        self._min_pairs = min_pairs
        self._entries: dict[str, SensitivityEntry] = {}

    def record(self, feature_key: str, gear: str, score: float) -> None:
        if not 0.0 <= score <= 1.0:
            raise ValueError("score must be within [0, 1]")
        entry = self._entries.setdefault(feature_key, SensitivityEntry())
        if gear == "low":
            entry.low_scores.append(score)
        elif gear == "max":
            entry.max_scores.append(score)
        # "high" runs are not part of the low/max pairing and are ignored

    def record_pair(self, feature_key: str, low_score: float, max_score: float) -> None:
        self.record(feature_key, "low", low_score)
        self.record(feature_key, "max", max_score)

    def pairs(self, feature_key: str) -> int:
        entry = self._entries.get(feature_key)
        return entry.pairs() if entry else 0

    def delta(self, feature_key: str) -> float | None:
        entry = self._entries.get(feature_key)
        if entry is None or entry.pairs() < self._min_pairs:
            return None
        return entry.delta()

    def snapshot(self) -> dict[str, Any]:
        return {
            "min_pairs": self._min_pairs,
            "entries": {
                k: {"low": list(v.low_scores), "max": list(v.max_scores)}
                for k, v in sorted(self._entries.items())
            },
        }

    @classmethod
    def from_snapshot(cls, data: dict[str, Any]) -> SensitivityMap:
        m = cls(int(data["min_pairs"]))
        for k, v in data["entries"].items():
            m._entries[k] = SensitivityEntry([float(x) for x in v["low"]], [float(x) for x in v["max"]])
        return m
