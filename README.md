# Genius Brain: Reasoning Gear Router (DualBrain / StackAlign)

Advisory routing layer that picks a reasoning gear (low/high/max) per task, records
hash-chained provenance (SHA-256 over canonical JSON), and adapts on retry.
Layout: `domain/` (pure) · `ports/` (interfaces) · `adapters/` (stubs/impls) · `infra/` (hashing, redaction) · `app/` (escalation, sensitivity map, ledger, orchestrator).

## Run
    make install      # pip install -e ".[dev]"
    make test         # pytest
    make lint         # ruff
    make typecheck    # mypy --strict
    make demo         # Brain-C -> router -> agent -> retry; prints the provenance chain

## Behavior
- Routing (`route_task`): high-risk classes -> max; sensitivity delta >=0.30 -> max, >=0.15 -> high, <0.05 -> low; tight budget handling per M2 (flags `budget_risk`); default high.
- Escalation (`escalate`): compile/syntax -> low; test failure -> at least high; security flag -> max (halt if already max); timeout/length -> low + `budget_risk`; cap 3.
- Provenance events: `route_advice`, `attempt_outcome`, `gear_change`, `retry_halt`, `task_summary`, `sensitivity_update`; approval (`brain_c_approval`) is written by Brain-C only.

## Assumptions
See `ASSUMPTIONS.md` (includes the list of changes made to the original spec code).

## LIMITATIONS / NEGATIVE INFO
- Not validated against a real DualBrain codebase; ports are proposals. "reimagined-fiesta" yielded nothing usable.
- All external pieces are STUBs: model providers, StackAlign gates, 5-Senses memory, Brain-C. Demo failures are scripted, not observed.
- The router cannot fix small-model factuality; verification still required. Gear is not an accuracy guarantee: M2's max gear scored only +0.4 over high, so escalation has diminishing returns (hence the cap of 3).
- High effort can underperform low under tight budgets (2k-token trap); the router flags `budget_risk` but cannot add tokens.
- Tool-use reliability is not addressed. No independent risk classifier: if Brain-C misstates `risk_class`, the router inherits it.
- Gear budgets, delta thresholds and escalation rows beyond the two specified are untuned choices.
- Sensitivity map is coarse (exact feature-key match, no confidence intervals, no drift handling); quality depends on the evaluator.
- Only the routing decision is deterministic; remote sampling is not.
- Hash chain is tamper-evident, not tamper-proof: a full rewrite is undetectable without external anchoring. StackAlign fingerprint compatibility is assumed.
- Redaction is best-effort regex (key names and `key=value` text), not a guarantee; model output and goal text are never logged, but `extra` fields supplied by callers are only pattern-redacted.
- Not thread-safe; local Makefile only, no CI.
- Do not bundle Minico weights; the license is unverified. Benchmark numbers in the source post are self-reported with caveats.
- pytest, ruff and mypy were unavailable offline in my sandbox: the 44 tests passed through a minimal pytest stand-in. Run `make test lint typecheck` locally to confirm.
