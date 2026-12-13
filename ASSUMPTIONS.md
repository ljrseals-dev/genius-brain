# Assumptions
1. Minico M2 three-gear semantics (low/high/max) are the reference behavior.
2. Effort gear maps to max_tokens + sampling hints (temperature, top_p), not separate weights.
3. Brain-C may override router output; the router never approves or delivers. Security policy is authoritative.
4. RiskClass is provided by Brain-C; v1 has no independent classifier.
5. Feature tags are caller-supplied and normalized (lowercase, `k:v`).
6. Provenance is append-only and hash-chained; tamper-evidence beyond the chain relies on external anchoring (not in v1).
7. Stub provider stands in for Minico-class local and DeepSeek-class remote models; gate results (compile, security...) are simulated via `ProviderError`.
8. Sensitivity scores (0..1) come from Brain-C's evaluator. The map predicts only after >=3 low/max pairs (`min_pairs`).
9. Delta thresholds (>=0.30 max, >=0.15 high, <0.05 low) and gear budgets are untuned placeholders.
10. Compatibility with the existing StackAlign SHA-256 fingerprint format is assumed, not verified. Hash = SHA-256 of canonical JSON (sorted keys, no whitespace, UTF-8, no NaN) of the record body.
11. The `Orchestrator` is a stand-in for Brain-C's dispatch loop. The pure routing logic is `route_task` / `escalate`.

## Changes from the original spec code (made to satisfy the non-negotiable constraints)
- Every route, attempt outcome, gear change, halt and summary is its own hash-chained record (spec wrote one unchained record per task and skipped escalations).
- Failures are typed (`ProviderError(kind)`) instead of every exception becoming `TEST_FAILURE`; unexpected exceptions propagate rather than being swallowed.
- `escalate` re-applies the target gear's profile clamped to the caller budget (spec kept the old max_tokens/temperature). SECURITY_FLAG at max halts. COMPILE/SYNTAX at low still retries (spec halted). TEST_FAILURE never lowers gear.
- Sensitivity map: no `len(text)/max_tokens` pseudo-score; scores are supplied by the evaluator, pairs are required, low-delta predicts LOW and large delta predicts MAX; snapshot persists through a `KnowledgeMemory` port.
- Redaction covers dict keys and key=value text (with a token-count allowlist) and runs on everything before hashing. Goal text is stored only as SHA-256; failure evidence only as SHA-256.
- JSONL store round-trips enums. Clamping can no longer exceed budgets below 512. `pydantic` dependency dropped (unused).
