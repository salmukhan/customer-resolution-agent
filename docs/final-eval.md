# Final evaluation (held-out test split)

Recorded before the run, 20 Dec 2026.

- Split: 40 test tasks × 3 attempts. Never run before; the model was chosen on train only.
- Config: agent gpt-6-luna, simulator v3 on gpt-6.1-terra, commit 56ae62a.
- Results are published as they come out: no reruns, no changes after seeing them.
- A rerun is allowed only if a provider error (429/5xx) cuts the run, and it is noted here.
- Reported: pass^1/2/3, $ per conversation and per resolved conversation, p50/p95.

## Results

Run `runs/20261220-100449`, 20 Dec 2026.

| Metric | Value |
|---|---|
| pass^1 / pass^2 / pass^3 | 0.667 / 0.550 / 0.500 |
| Stable pass / flaky / stable fail | 20 / 14 / 6 |
| Stable failures | 27, 36, 45, 71, 100, 111 |
| Agent cost per conversation | $0.0020 (simulator $0.0045) |
| p50 latency per agent turn | 3.32 s |
| Total cost of the run | $0.78 |

- No provider errors; no rerun.
- The first launch selected zero tasks (split passed positionally into task_ids) and ran no conversation; fixed before this run.
- Test is below train (74 × 2: pass^1 0.743, pass^2 0.649): train tasks were used for error analysis, prompt changes and simulator fixes, so they are optimistic. One test task is 2.5 pp; the gap is about three tasks.