from __future__ import annotations

from enum import Enum


class Gear(str, Enum):
    LOW = "low"
    HIGH = "high"
    MAX = "max"


GEAR_PROFILES: dict[Gear, dict[str, float | int]] = {
    Gear.LOW: {"max_tokens": 3000, "temperature": 0.0, "top_p": 1.0},
    Gear.HIGH: {"max_tokens": 7000, "temperature": 0.2, "top_p": 0.95},
    Gear.MAX: {"max_tokens": 8192, "temperature": 0.1, "top_p": 0.9},
}


def gear_rank(g: Gear) -> int:
    return {Gear.LOW: 0, Gear.HIGH: 1, Gear.MAX: 2}[g]
