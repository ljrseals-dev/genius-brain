"""Demo: Brain-C -> router -> agent -> retry cycle; prints the provenance chain."""

from __future__ import annotations

import itertools

from genius_brain.adapters.brain_c_stub import BrainCStub
from genius_brain.adapters.memory_layer import InMemoryKnowledgeMemory
from genius_brain.adapters.stackalign_stub import StackAlignAgentStub
from genius_brain.adapters.stub_provider import ScriptedStubProvider
from genius_brain.domain.models import FailureKind, Outcome, Task
from genius_brain.infra.provenance import ProvenanceLog
from genius_brain.ports.model_provider import ModelResponse
from genius_brain.router import GearRouter


def _print_chain(log: ProvenanceLog) -> None:
    print(f"{'#':>2}  {'event':<18} {'task':<10} {'hash':<14} {'prev':<14} detail")
    for r in log.records:
        p = r.payload
        detail = (
            p.get("advice", {}).get("gear")
            or p.get("to_gear")
            or p.get("gear")
            or p.get("reason", "")
        )
        extra = ""
        if r.event == "gear_change":
            extra = f" {p['from_gear']}->{p['to_gear']} ({p['failure']})"
        elif r.event == "outcome":
            extra = f" tokens={p['tokens_spent']} failure={p['failure']}"
        print(f"{r.index:>2}  {r.event:<18} {r.task_id:<10} {r.hash[:12]}.. {r.prev_hash[:12]}.. {detail}{extra}")


def main() -> int:
    ticks = itertools.count(0)
    log = ProvenanceLog(clock=lambda: f"2026-01-01T00:00:{next(ticks):02d}Z")
    memory = InMemoryKnowledgeMemory()
    router = GearRouter(log, memory=memory)

    script = [
        ModelResponse("draft v1", 3900, "stop", {"gate": "compile_error"}),
        ModelResponse("draft v2", 800, "stop", {"gate": "security_flag"}),
        ModelResponse("draft v3", 9100, "stop", {"gate": "ok", "quality": 0.92}),
    ]
    provider = ScriptedStubProvider(script, name="minico-stub")  # STUB
    brain_c = BrainCStub(router, StackAlignAgentStub(provider), log)

    task = Task("T-001", "refactor", "Refactor the auth middleware", complexity=0.55)
    result = brain_c.run_task(task)

    print("=== Provenance chain ===")
    _print_chain(log)
    print(f"\ndelivered={result.delivered} attempts={result.attempts} final_gear={result.final_gear}")
    print(f"spend by gear: {router.spend_summary()}")

    print("\n=== Gear sensitivity map ===")
    probe = Task("T-002", "refactor", "Refactor the billing module", complexity=0.55)
    for i in range(3):
        t = Task(f"P-{i}", "refactor", "paired probe", complexity=0.55)
        router.record_paired_run(
            t,
            Outcome(True, FailureKind.NONE, 900, 0.55),
            Outcome(True, FailureKind.NONE, 8800, 0.88),
        )
    advice = router.advise(probe)
    print(f"predicted gear for T-002: {advice.gear.value} (source={advice.source}, advisory={advice.advisory})")

    print(f"\nchain verified: {log.verify()} ({len(log.records)} records, head={log.head[:16]}..)")
    return 0 if log.verify() else 1


if __name__ == "__main__":
    raise SystemExit(main())
