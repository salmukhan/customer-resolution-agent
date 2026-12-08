# AI Customer Resolution Agent

A transactional support agent for an online store: it looks up customers and orders, answers policy questions, and cancels, returns or exchanges orders — with human approval and measurable reliability.

## Status

- ✅ Store environment: τ-bench retail database, 16 ported tools, gold-action replay
- ✅ Help-center corpus in Postgres: policy sections + product catalog
- ✅ Baseline evals: intent, retrieval, task success, latency, cost
- ⏳ Planned: semantic retrieval (pgvector), policy-aware agent, human approval for write actions, deployment, voice channel

## Architecture

```mermaid
flowchart LR
    C[Customer<br/>chat / voice] --> A[Agent loop]
    A <--> L[LLM<br/>OpenAI]
    A --> T[Store tools<br/>τ retail, in memory]
    A -.-> S[search_help_center<br/>planned]
    S -.-> P[(Postgres<br/>help-center docs)]
    T -.-> H[Human approval<br/>planned]
    E[Eval harness<br/>customer simulator + DB hash] --> A
```

## Baseline

Custom evals based on τ-bench (retail).

| Metric | Value | Setup |
|---|---|---|
| Intent accuracy | 0.90 | Bitext sample: 297 messages, 27 intents; gpt-4.1-mini, zero-shot |
| Retrieval recall@5 | 0.94 | 31 questions with a gold document; Postgres full-text search |
| Task success | 70% (14/20) | 20 train tasks; gpt-4.1-mini agent, no policy in prompt; gpt-4.1 customer simulator |
| p50 latency per agent turn | 3.3 s | Same agent setup |
| Cost per conversation | $0.020 | Agent tokens only |

**How task success is measured:** the agent works on a fresh copy of the store; the task's reference actions are replayed on another fresh copy; the task passes if both databases end up identical (hash match).

**Caveats**
- 20 tasks, single run — noisy: two runs gave the same 70% with different failing tasks.
- The DB check verifies the outcome, not policy compliance (e.g. the baseline agent skips identity checks).
- Small corpus (~8 policy sections + 50 products), so recall@5 is optimistic.

## Data

- [τ²-bench](https://github.com/sierra-research/tau2-bench) retail domain, v2.0.0 (MIT): store database, policy, tasks. Only the data is used; tools are ported to plain Python functions.
- [Bitext customer support dataset](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) (CDLA-Sharing-1.0): 297-row stratified sample in `data/bitext_sample.jsonl`.

## Run

Requires Python 3.14, uv, Docker. Put `OPENAI_API_KEY` and `DATABASE_URL=postgresql://postgres:postgres@localhost:5432/app` in `.env`.

```bash
docker compose up -d db
uv run --env-file .env python -m corpus.build_corpus
uv run --env-file .env python -m evals.gold_replay   # sanity check of the ported tools
uv run --env-file .env python -m evals.baseline      # all baseline metrics (~25 min)
```