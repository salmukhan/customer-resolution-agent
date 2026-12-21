# Performance & cost — 17 Dec 2026

Custom evals based on τ-bench (retail), 74 train tasks. Agent `gpt-6-luna`, simulator `gpt-6.1-terra`.

## Summary

- OpenAI prompt caching was already on by default. Our cost counter ignored `cached_tokens`
  and overstated agent cost ~5× ($0.0094 → real $0.0017 per conversation).
- Goal (−50% agent $ per resolved conversation at pass^1 ≥ 0.70) not met: $0.0023 → $0.0023.
  The cheap lever was already in place. The biggest measured lever is the model, and it moves cost up.
- Quality held: pass^1 0.777 (74×2) vs 0.743 (16 Dec 2026, 74×3); LLM calls per conversation −11%.

## Before / after

| metric | baseline, 16 Dec 2026 (74×3) | real before (74×1, cache-aware) | after (74×2) |
|---|---|---|---|
| pass^1 / pass^k | 0.743 / 0.554 (k=3) | 0.757 / n/a | 0.777 / 0.676 (k=2) |
| agent $ / conversation | 0.0094* | 0.0017 | 0.0018 |
| agent $ / resolved | 0.0127* | 0.0023 | 0.0023 |
| cached share of input | n/a | 96% | 95% |
| LLM calls / conversation | 15.3 | 15.6 | 13.6 |
| turn p50 / p95, s | 4.61 / 15.74 | 7.16 / 20.83** | 6.24 / 24.11*** |

\* every input token at the full price (cache ignored).
\** slow OpenAI window; latency is compared only between back-to-back runs.
\*** different time window (17:52–18:10); not comparable with the other runs.

## Decisions

| Change | Result | Decision |
|---|---|---|
| Cache-aware cost (`cached`, `cache_write`) | counter matches billing | done |
| `prompt_cache_key` | prefix already shared across conversations (3.7k cache writes per conversation vs 7.4k for a single task) | considered, not done |
| Parallel read-only tool calls; writes and transfer alone, enforced in code | back-to-back runs: p50 −17%, p95 −25%, LLM calls −11%; below the pre-set bars (p50 −20%, calls −15%) | kept by judgment (no harm found); final run pass^1 0.777 ≥ 0.70 |
| Provider fallback to `claude-haiku-5-5` via Anthropic's OpenAI-compatible endpoint | forced fallback: 10/10, p50 2.6 s, $ per conversation ×6.7 (no caching through the compat layer) | done. Switches on timeout, 429, 5xx and 401, but not on 400, which means a bug on our side; production path is the native Anthropic SDK with caching |
| Agent model `gpt-4.1-mini` → `gpt-6-luna` | $ −75%, p50 +70%, pass^1 within noise | kept; the gpt-4.1 family shuts down on 14 Jan 2027 |
| Embedding timeout + full-text fallback | search runs on a minority of turns; it failed during the quota incident (429 on embeddings) | done on 18 Dec 2026: 3 s timeout, no retry; full-text only when embeddings fail |
| Routing luna → terra for exchange | terra: 4/18 exchange failures (bar ≤ 3); better in every category (pass^1 0.892 vs about 0.78, one 74×1 run); $ per resolved ×5 | considered, not done; the terra-as-default experiment (74×3 each) was not run before release and is in the backlog |

## Notes

- A metric is code too: the cost counter was checked against billing, and it was wrong.
- Latency: p50 of the same code varies from 4.5 to 7.2 s by time of day, so latency is compared only between back-to-back runs with the same parallelism.
- $ per resolved conversation ignores the cost of a human handling a failed one. With it,
  +16 pp resolution for +$0.009 per conversation (~$0.06 per extra resolved conversation)
  favors the stronger model.
- pass^1 of the same code on 74×1 varied 0.649–0.797 in one day; decisions use multi-pass runs.
- Caveat for the terra run: the simulator (also terra) ran with `reasoning_effort="none"`.
- The final 74×3 run lost its third pass to an exhausted OpenAI quota (429 `insufficient_quota`);
  "after" uses the two clean passes (74×2).
- Live fallback check: on the quota 429 the agent switched to Claude as designed, but the simulator
  still depends on OpenAI, a single point of failure for evals.