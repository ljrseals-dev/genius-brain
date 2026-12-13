# Genius Brain: reasoning gear router

Advisory `low / high / max` reasoning-gear router for the DualBrain / StackAlign pipeline.
Brain-C asks the router for a gear before dispatching to Brain-L / StackAlign agents; every
decision lands in a SHA-256 hash-chained provenance log.

## Layout
- `domain/` pure logic: models, `select_gear` / `escalate` policy, sensitivity map
- `ports/` interfaces: `ModelProvider`, `KnowledgeMemory`, `ProvenanceSink`
- `adapters/` STUBs (provider, memory layer, Brain-C, StackAlign agent) + JSONL sink
- `infra/` canonical JSON + hashing, redaction, provenance chain
- `router.py` `GearRouter` service; `demo.py` end-to-end cycle

## Run
```
make install      # pip install -e ".[dev]"
make test         # pytest -q (no network)
make lint         # ruff
make typecheck    # mypy --strict
make demo         # Brain-C -> router -> agent -> retry, prints provenance chain
```

## Behavior
- **Selection:** security-sensitive -> max; else sensitivity-map prediction; else complexity heuristic.
- **Retry:** compile/syntax failure -> lower gear; security gate flag -> max; test failure -> raise; timeout -> lower; halt to Brain-C after 3 attempts.
- **Sensitivity map:** paired low/max runs give mean quality gain per (kind, complexity bucket); predicts a gear once >=3 pairs exist.
- **Provenance:** events `route_advice`, `outcome`, `gear_change`, `retry_halt`, `sensitivity_update`, plus Brain-C's own `brain_c_approval`. Payloads are redacted before hashing; prompts are stored only as SHA-256.

## Assumptions
See `ASSUMPTIONS.md` (Minico M2 gear semantics; effort = token budget + sampling hint; security policy authoritative, router advisory).

## LIMITATIONS / NEGATIVE INFO
- **No real model, microVM, or 5-Senses integration.** Everything external is a STUB; the demo's gate failures are scripted, not observed.
- **The router never executes model output.** It also cannot verify that a gate result is true; it trusts what Brain-C reports.
- **Gear budgets and thresholds are untuned guesses.** Nothing here shows that max beats low on your workloads; the sensitivity map exists to measure that, and its predictions need real paired runs.
- **The sensitivity map is coarse:** 3 complexity buckets, per-kind only, no confidence intervals, no drift handling. Quality scores are only as good as the evaluator.
- **Escalation rows beyond the two specified are my choices** (see ASSUMPTIONS.md). "Lower gear on compile failure" assumes shallow errors; deep type/logic errors may need the opposite.
- **Hash chain is tamper-evident, not tamper-proof.** Someone who rewrites the whole chain can forge it; anchor `head` externally (e.g. a timestamping service) for stronger guarantees. Compatibility with the existing StackAlign fingerprint format is assumed, not tested.
- **Redaction is pattern-based.** It catches the required key names and `key=value` text, not free-form secrets (e.g. a bare `sk-...` string in prose). The token-count allowlist is explicit; new count-style field names must be added.
- **Single-process, in-memory, not thread-safe.** No locking on the log or map.
- **Tooling not run in my sandbox:** `pytest`, `ruff` and `mypy` were unavailable offline. The 43 tests were run through a minimal shim and passed; run `make test lint typecheck` on your machine to confirm.
