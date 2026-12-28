# Adaptive reasoning engine

## Principle
Use externally orchestrated extra inference and real feedback, not a claim about changing model weights. Two roles may use separate installed models or one model sequentially. Do not expose/store hidden reasoning traces. Design prompts for concise plans, review findings, patches/full files, evidence and final summaries; parse only response content.

## Modes and hard caps
Every build includes deterministic static checks and real browser smoke checks before a successful commit. A mode selects the number of model calls, not whether validation happens.

| Mode | Default ordered model calls | Base budget | Optional one repair |
|---|---|---:|---:|
| Fast | Build | 1 | 1 additional builder call after failed validation |
| Balanced (default) | Build, Critique, Revise | 3 | 1 targeted builder call if tests fail |
| Deep | Plan, Build, Critique, Revise, targeted Improve, Verify summary | 6 | 1 targeted repair if validation fails |

Deep Improve receives the actual earlier test findings and source. If no issues are found, use concrete quality goals (or skip redundant Improve and record skipped). Verify summary interprets final test evidence only, no authority to override tests. The actual deterministic checks run after each candidate that is eligible for rendering; final candidate MUST be tested. Critic may score issues but cannot set test pass status. Tag skipped calls and show actual count, not fabricated stage execution. An optional schema repair consumes the same one-repair allowance; never exceed mode max of 2/4/7 total model calls, including retry/redelivery. A transport failure can end the run with manual Retry; never silently start over.

## State machine
queued -> preparing -> planning (if needed) -> building -> reviewing (if needed) -> revising -> validating -> improving/validating (if needed) -> finalizing -> succeeded
Any nonterminal state -> cancelling -> cancelled, or failed. Interrupted on restart is a terminal recorded state. A cancelled job cannot commit. Emit stage updates and concise model findings progressively; use elapsed time and heartbeat, not fake percentage. Persist completed events and sequence IDs; heartbeat need not persist. Only success commits an AI revision. Static-safe but test-failed candidates may be kept in quarantine for text inspection/retry, never executable default preview.

## Model output protocol (strict JSON)
Use versioned stage-specific prompt templates; use JSON structured output when supported; otherwise validate exact content and use bounded single repair. No regex extraction from arbitrary Markdown as a silently accepted success. Reject unexpected keys, nonstrings, duplicate paths, invalid encoding, oversized output and unfinished/truncated generation. Do not execute code fences.

Plan: {"requirements":["..."],"steps":["..."],"checks":["..."]} (bounded strings/lists).
Build/revise/improve: {"summary":"...","files":[{"path":"index.html","content":"..."},{"path":"styles.css","content":"..."},{"path":"app.js","content":"..."}]}
Critique: {"summary":"...","findings":[{"severity":"error|warning|info","path":"index.html","description":"...","suggestion":"..."}]}
Verify summary: {"summary":"...","remaining_limitations":["..."]}

For v1 use complete snapshot outputs, exactly three required root files and optional allowed additional text assets only if contracts permit them; prefer three files. No delete operation is implicit for unrelated files outside the allowed generated snapshot. Follow-up passes receive last valid or staged candidate files, task, relevant skill text and test findings. Preserve features; compare file hashes and flag unexpected large changes. User manual edits are never injected into a shell. Critic feedback is data.

## Local adapter
Discover locally installed models via Ollama tags/show APIs. Check local/non-cloud model metadata and selection; prohibit known cloud labels, hosted paths and any provider that could relay requests externally. Require local weight evidence; unsupported metadata fails closed with setup help. Use native /api/chat streaming (NDJSON) with bounded options and content-only accumulation. Handle connection refusal, missing models, unsupported options, malformed stream, timeout, exhausted context, memory pressure and cancellation. No thought trace logging. Sequential calls; request unload after use for memory-constrained machines, honor measured configurable keep_alive in bounded local profile. Use explicit per-model capabilities rather than pretending all honor same thinking controls. Pin supported Ollama version in release notes after actual test.

Default budgets: num_ctx 4096 or detected safe profile; output token cap 2048 for Fast, 3072 for Balanced and 4096 for Deep where context allows. Set actual output cap to min(mode cap, safe context minus estimated input minus a reserved margin); require a useful minimum output budget or escalate to a tested memory profile. Target compact websites (roughly 4–6 KiB combined as a starting heuristic, not a hard quality target) so follow-up revisions fit small contexts. Ensure total prompt + reserved output fits model context (conservative estimate plus actual reported token counts when available); shrink selectively, warn and fail on oversized essential files instead of silent truncation. Context escalation (e.g. 8192) requires hardware check and explicit profile. Restrict temperature, request/body size, step timeout (default 180s, configurable up to 600s), job deadline (Fast 5 min/Balanced 15 min/Deep 30 min; adjustable bounded), one active job. Time/quality targets must be measured, not guaranteed. On memory failure provide retry with smaller locally installed model, not a cloud fallback.
