"""Gear sensitivity map: predicts gear from paired low/max runs (no full trials)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from genius_brain.domain.models import Gear


@dataclass(frozen=True)
class Prediction:
    gear: Gear
    samples: int
    mean_gain: float
    mean_extra_tokens: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "gear": self.gear.value,
            "samples": self.samples,
            "mean_gain": round(self.mean_gain, 6),
            "mean_extra_tokens": round(self.mean_extra_tokens, 3),
        }


class SensitivityMap:
    """Per (task kind, complexity bucket): mean quality gain of MAX over LOW.

    gain < low_gain -> LOW suffices; gain < high_gain -> HIGH; else MAX.
    Returns None until `min_samples` paired runs exist (never guesses).
    """

    def __init__(
        self,
        min_samples: int = 3,
        low_gain: float = 0.05,
        high_gain: float = 0.15,
        buckets: int = 3,
    ) -> None:
        if min_samples < 1 or buckets < 1:
            raise ValueError("min_samples and buckets must be >= 1")
        if not low_gain < high_gain:
            raise ValueError("need low_gain < high_gain")
        self._min = min_samples
        self._low = low_gain
        self._high = high_gain
        self._buckets = buckets
        self._cells: dict[str, dict[str, float]] = {}

    def _key(self, kind: str, complexity: float) -> str:
        bucket = min(int(complexity * self._buckets), self._buckets - 1)
        return f"{kind}|b{bucket}"

    def record(
        self,
        kind: str,
        complexity: float,
        low_quality: float,
        max_quality: float,
        low_tokens: int,
        max_tokens: int,
    ) -> None:
        for q in (low_quality, max_quality):
            if not 0.0 <= q <= 1.0:
                raise ValueError("quality must be within [0, 1]")
        cell = self._cells.setdefault(
            self._key(kind, complexity), {"n": 0.0, "sum_gain": 0.0, "sum_extra_tokens": 0.0}
        )
        cell["n"] += 1
        cell["sum_gain"] += max_quality - low_quality
        cell["sum_extra_tokens"] += max_tokens - low_tokens

    def predict(self, kind: str, complexity: float) -> Prediction | None:
        cell = self._cells.get(self._key(kind, complexity))
        if cell is None or cell["n"] < self._min:
            return None
        n = cell["n"]
        gain = cell["sum_gain"] / n
        gear = Gear.LOW if gain < self._low else Gear.HIGH if gain < self._high else Gear.MAX
        return Prediction(gear, int(n), gain, cell["sum_extra_tokens"] / n)

    def snapshot(self) -> dict[str, Any]:
        return {
            "params": {
                "min_samples": self._min,
                "low_gain": self._low,
                "high_gain": self._high,
                "buckets": self._buckets,
            },
            "cells": {k: dict(v) for k, v in sorted(self._cells.items())},
        }

    @classmethod
    def from_snapshot(cls, data: dict[str, Any]) -> SensitivityMap:
        p = data["params"]
        smap = cls(int(p["min_samples"]), float(p["low_gain"]), float(p["high_gain"]), int(p["buckets"]))
        smap._cells = {k: {kk: float(vv) for kk, vv in v.items()} for k, v in data["cells"].items()}
        return smap
