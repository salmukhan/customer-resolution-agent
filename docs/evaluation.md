# Evaluation

Custom evals based on τ-bench (retail): 114 tasks with the official split, 74 train and 40 test. The test split is locked in code (`ALLOW_TEST=1`) and was run once, for the final numbers ([final-eval.md](final-eval.md)).

- Task success is checked by code: the final database must match the one produced by the task's reference actions. Consent and policy are checked separately (see below).
- A single run over 74 tasks swings by about ±7 pp, so decisions are made on several attempts per task.

| Layer | What it checks | How |
|---|---|---|
| Task success | The outcome | Code: replay the task's reference actions on a fresh copy, compare database hashes |
| pass^k | Reliability | Every task k times; pass^k = C(c, k) / C(n, k), averaged over tasks |
| Code checks | Facts the agent must communicate, identity grounded in customer messages | `evals/checks.py` |
| LLM judge `confirm` | Did the customer explicitly agree before each write? | `evals/judge.py`, majority of 3 |
| CI gate | Regressions | 10 stable tasks × 3 against `baseline.json` |

**User simulator.** An LLM (`gpt-6.1-terra`) plays the customer from the task's scenario. It is a measurement tool: one prompt fix moved task success by 35 pp with the same agent. It went through three versions before the reference runs were recorded. Each version was chosen by the simulator's own errors, never by the agent's score.

**Error analysis.** 30 traces (16 failures and 14 random successes), first error per trace, open coding then axial coding ([error-analysis.md](error-analysis.md)). Wrong action data 7, policy violations 6, step limit 4, measurement problems 4, weak handoff 1. Reviewing successes mattered: four of the six policy violations passed the database check.

**Judge.** The judge gives a binary verdict on one failure mode, with reasoning before the verdict. Its input is narrow: one fragment per write call. It runs on a different model from the agent and never sees the agent's own `call_reason`, because a self-report can lie. It is calibrated against 30 hand labels by TPR and TNR, not by % agreement. With few violations, a judge that always says "ok" still gets high agreement ([judge-calibration.md](judge-calibration.md)).

| Version | Change | TPR | TNR |
|---|---|---|---|
| v1 | Only the agent's last message | 0.89 | 0.62 |
| v2 | + conversation text | 1.00 | 0.62 |
| v3 | Amount not required, matching the [labeling rules](labeling-rules.md) | 0.89 | 1.00 |

The remaining miss, a card id, is something a judge can't verify, so it belongs in code.

**What the judge found.** 78% of train tasks passed the database check, but only 50% passed it with consent before every write: 19 tasks reached the right database while skipping consent. That finding is why customer confirmation moved into code. The judge predates the two-step write and still counts the first, unexecuted proposal as a violation. It needs an update before its numbers are comparable again.

## CI

Two levels in GitHub Actions:
- **`tests`** on every push: Ruff (lint and format check) and pytest, about 17 s.
- **`evals`** on `main`, pull requests and on demand. A Postgres + pgvector service container is loaded with the corpus and the index. Then `evals.regression` runs 10 stable train tasks × 3 against `baseline.json`. It turns red on any task at 0/3, more than 7 failed runs out of 30, a model change or a missing task. The threshold sits above an A/A run of the same code, which gave 4 failures out of 30 from noise alone.
- **Budget.** An estimate before the start: over the $1 limit, the job exits with code 2 and no conversation runs. Then each task reserves its estimate before it starts and settles the actual cost after. Stopping on budget is red, not green on partial data.
- **Checked by breaking it on purpose.** Hiding the write tools turned `evals` red (8 of 10 tasks at 0/3) while `tests` stayed green. A $0.10 budget stopped the run before any conversation. A prompt rule "don't modify orders" stayed green: the model ignored it, so the behavior honestly didn't change.
- A separate restricted OpenAI key, `concurrency` so two eval runs never overlap, uploaded run artifacts, tracing off. The full 74 × 3 run is a manual workflow (`full-evals.yml`, about $5).

## Limitations

- **Evals approve everything automatically.** They measure the agent, not the approval flow; the reject and pause paths are covered by unit tests.
- **Stable failures.** 12 train tasks fail in both attempts (20, 37, 41, 52, 58, 59, 72, 88, 91, 98, 99, 107), mostly in the action-data and policy categories from error analysis. Task 52 contradicts itself: its own scenario is inconsistent.

## Run

```bash
uv run --env-file .env python -m evals.gold_replay    # sanity check of the ported tools
uv run --env-file .env python -m evals.run_tasks 20 --k 3 --budget 2   # train tasks, k attempts each, budget cap; traces in runs/
uv run --env-file .env python -m evals.check_run runs/<timestamp>       # code checks + judge → checks.json
uv run --env-file .env python -m evals.regression                       # the CI gate, locally
FORCE_FALLBACK=1 uv run --env-file .env python -m evals.run_tasks 10    # run on the fallback provider
```

The held-out test split is for the final evaluation only:

```bash
ALLOW_TEST=1 uv run --env-file .env python -m evals.run_tasks 40 --split test --k 3 --budget 3
```
