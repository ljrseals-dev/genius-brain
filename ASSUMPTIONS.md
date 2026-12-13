# Assumptions

1. **Minico M2 gear semantics are the reference.** Three gears, `low < high < max`; higher gear = more reasoning effort.
2. **Effort = budget + sampling hint.** A gear maps to `max_tokens`, `temperature`, `top_p`. It never selects a different model or weight. Defaults (1024/4096/16384 tokens) are tunable placeholders, not measured values.
3. **Security policy is authoritative.** The router's output is advisory (`GearAdvice.advisory is True`). Brain-C may override it; the router cannot approve, deliver, or execute.
4. **Brain-C supplies `complexity` (0..1) and `security_sensitive`.** The router does not estimate difficulty from prompt text.
5. **Quality scores (0..1) come from Brain-C's evaluator.** The sensitivity map trusts them as given.
6. **Escalation table (spec only fixed two rows; the rest are my choices):**
   compile/syntax -> lower one gear; security gate flag -> max (halt if already at max);
   test failure / unknown -> raise one gear; timeout -> lower one gear; `max_attempts=3` then halt to Brain-C.
7. **Precedence:** security policy > sensitivity-map prediction > complexity heuristic.
8. **Sensitivity map cells** are keyed by `(task kind, complexity bucket)` with 3 buckets, need >=3 paired runs, and use gain thresholds 0.05 / 0.15 (MAX-minus-LOW quality). All tunable.
9. **Provenance hash** = SHA-256 over canonical JSON (sorted keys, no whitespace, UTF-8, no NaN) of `{index, prev_hash, timestamp, event, task_id, payload}`; genesis `prev_hash` is 64 zeros. Compatibility with the existing StackAlign fingerprint format is *assumed*, not verified.
10. **Redaction** uses the required regex `(api[_-]?key|token|secret|password)` on keys and `key=value` text, with an explicit allowlist for token *counts* (`max_tokens`, `tokens_spent`, ...), otherwise every budget field would be masked.
11. **Stubs** stand in for Brain-C, the StackAlign agent/microVM gates, the 5-Senses memory layer, and the Minico/DeepSeek providers. Gate results are simulated through response metadata.
