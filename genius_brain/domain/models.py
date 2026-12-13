from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from genius_brain.domain.gears import Gear

GENESIS_HASH = "0" * 64


class RiskClass(str, Enum):
    EXTRACTION = "extraction"
    FORMATTING = "formatting"
    REASONING = "reasoning"
    SECURITY = "security"
    POLICY = "policy"
    CROSS_REPO_REFACTOR = "cross_repo_refactor"


class FailureKind(str, Enum):
    SYNTAX = "syntax"
    COMPILE = "compile"
    TEST_FAILURE = "test_failure"
    SECURITY_FLAG = "security_flag"
    TIMEOUT = "timeout"
    LENGTH_LIMIT = "length_limit"


@dataclass(frozen=True)
class TaskEnvelope:
    task_id: str
    goal: str
    risk_class: RiskClass
    token_budget: int
    repo: str | None = None
    constraints: tuple[str, ...] = ()
    features: tuple[str, ...] = ()  # normalized feature tags for sensitivity map

    def __post_init__(self) -> None:
        if not self.task_id:
            raise ValueError("task_id must be non-empty")
        if self.token_budget <= 0:
            raise ValueError("token_budget must be > 0")

    def feature_key(self) -> str:
        # canonical, order-independent key
        return "|".join(sorted(self.features)) + f"#risk:{self.risk_class.value}"

    @property
    def goal_sha256(self) -> str:
        """The goal text may hold secrets; provenance stores only this fingerprint."""
        return hashlib.sha256(self.goal.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class GearDecision:
    """ADVISORY. Brain-C may follow, override or ignore it."""

    task_id: str
    gear: Gear
    rationale: str
    max_tokens: int
    temperature: float
    budget_risk: bool = False
    escalation_policy_id: str = "default-v1"
    budget_cap: int = 8192  # caller's token budget; escalations re-clamp to it
    top_p: float = 1.0
    advisory: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "gear": self.gear.value,
            "rationale": self.rationale,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "budget_risk": self.budget_risk,
            "budget_cap": self.budget_cap,
            "escalation_policy_id": self.escalation_policy_id,
            "advisory": self.advisory,
        }


@dataclass(frozen=True)
class FailureSignal:
    task_id: str
    kind: FailureKind
    evidence: str = ""


@dataclass(frozen=True)
class ProvenanceRecord:
    """Hash-chained record. sha256 = SHA-256(canonical_json(body()))."""

    index: int
    prev_hash: str
    event: str
    task_id: str
    gear: Gear | None
    decision_rationale: str
    failure_kind: FailureKind | None
    outcome: str
    token_spend: int
    timestamp: str
    sha256: str
    extra: dict[str, Any] = field(default_factory=dict)

    @staticmethod
    def now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    def body(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "prev_hash": self.prev_hash,
            "event": self.event,
            "task_id": self.task_id,
            "gear": self.gear.value if self.gear else None,
            "decision_rationale": self.decision_rationale,
            "failure_kind": self.failure_kind.value if self.failure_kind else None,
            "outcome": self.outcome,
            "token_spend": self.token_spend,
            "timestamp": self.timestamp,
            "extra": self.extra,
        }

    def to_dict(self) -> dict[str, Any]:
        return {**self.body(), "sha256": self.sha256}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProvenanceRecord:
        return cls(
            index=int(d["index"]),
            prev_hash=str(d["prev_hash"]),
            event=str(d["event"]),
            task_id=str(d["task_id"]),
            gear=Gear(d["gear"]) if d["gear"] else None,
            decision_rationale=str(d["decision_rationale"]),
            failure_kind=FailureKind(d["failure_kind"]) if d["failure_kind"] else None,
            outcome=str(d["outcome"]),
            token_spend=int(d["token_spend"]),
            timestamp=str(d["timestamp"]),
            sha256=str(d["sha256"]),
            extra=dict(d["extra"]),
        )
