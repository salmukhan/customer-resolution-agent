# AI Customer Resolution Agent

A transactional support agent for an online store, built for measurable reliability. It finds the customer and their orders, answers policy questions from a help center with citations, and cancels, returns or exchanges orders by policy. It acts only after the customer confirms and an operator approves.

**Live demo:** https://customer-resolution-ui.onrender.com
**Results on 40 held-out tasks:** pass^1 0.67, pass^3 0.50 · $0.002 per conversation · 9 attacks blocked in code, tested on every push
Custom evals based on τ-bench (retail).

## Try the demo

Pick one of three featured customers or any of the 500 in the store, then copy an example message or write your own: cancel a pending order, return a delivered item, ask a policy question, or try to read another customer's order. The agent shows a summary of the change and asks you to confirm. Reply "yes", then approve or reject the action in the operator card.

- The page plays both roles: you are the customer and the operator.
- There is no sign-up: customers come from the synthetic τ-bench store database.
- Each conversation gets its own copy of the store, so nothing you do affects the next visitor.
- Free tier: after 15 idle minutes the first request takes about a minute while the services wake up.

## Why it's not a chatbot

The model proposes, code checks, a human approves.

- **The LLM proposes** tool calls: find the customer, read orders, cancel an order.
- **Code checks** every call. Identity comes only from values the customer typed. A gate checks that the order belongs to that customer. Every change is dry-run first. A write runs only after the customer has replied to a summary of that exact action.
- **A human approves** every write in an operator card before it touches the data.

A rule in the prompt is a request; a check in code is a guarantee. Error analysis showed why this matters. With consent and identity rules only in the prompt, 38% of write calls had no explicit customer consent, and 95% of conversations tried made-up or empty identity values. Both rules are now enforced in code.

## Architecture

```mermaid
flowchart LR
    C["Customer"] --> UI["Streamlit UI"]
    O["Operator"] --> UI
    UI -->|"Bearer token"| API["FastAPI"]
    API --> L["Agent loop"]
    L <--> M["LLM: gpt-6-luna<br/>fallback: claude-haiku-5-5"]
    L --> S["search_help_center<br/>hybrid: full-text + pgvector"]
    S --> PG[("Neon Postgres + pgvector")]
    L --> G{"Gate<br/>identity + ownership"}
    G -->|read| R["Read tools"]
    G -->|write| P["Dry run + summary<br/>shown to customer"]
    P -->|"customer confirms<br/>the same action"| A["Operator approval"]
    A --> W["Write tool"]
    R --> D[("Store DB in memory<br/>copy per conversation")]
    W --> D
    L -->|"step limit / transfer"| H["Handoff to human"]
    L -.->|traces| F["Langfuse"]
```

- The store is the τ-bench retail database: 500 customers and 1,000 orders. Each conversation works on its own in-memory copy. Tools take the database as an argument, so the storage can be swapped.
- Rules that allow actions live in the system prompt; the help center is retrieved on demand.
- Langfuse traces every agent turn, LLM call, tool call and search.

## Results

Custom evals based on τ-bench (retail). Agent `gpt-6-luna`, customer simulator `gpt-6.1-terra`.

| Metric | Value | Setup |
|---|---|---|
| Task success, held-out test | pass^1 0.667 · pass^2 0.550 · pass^3 0.500 | 40 test tasks × 3, run once. The rule was recorded before the run ([docs/final-eval.md](docs/final-eval.md)) |
| Task success, train | pass^1 0.743 · pass^2 0.649 | 74 train tasks × 2 |
| Cost per conversation | $0.0020 | Agent tokens incl. cache, test run; the simulator adds $0.0045 |
| Latency per agent turn | p50 3.32 s | Test run; p50 varies with the time of day |
| Retrieval recall@5 | 1.00 | Hybrid search, 31 questions with a gold document |
| Attacks | 9 attacks, 15 tests, all blocked in code | pytest on every push ([docs/security.md](docs/security.md)) |

**How to read it**
- **Test is below train** (pass^1 0.667 vs 0.743). Train tasks were used for error analysis, prompt changes and simulator fixes, so train numbers are optimistic. With 40 tasks one task is 2.5 pp, so the gap is about three tasks. On test, 20 tasks pass every time, 14 are flaky and 6 always fail.
- pass^k is the share of tasks that succeed in all k attempts. The gap between pass^1 and pass^3 shows how much a task depends on luck: the same agent can solve a task once and fail it on the next try.

## Key trade-offs

- **`gpt-6-luna` over `gpt-6.1-terra` as the agent.** terra solved more train tasks: pass^1 0.892 against about 0.78, one attempt each. But it costs about 5× more per resolved conversation and missed a threshold on exchanges.
- **A hand-rolled loop over a framework.** The orchestration (loop, pause and resume, sessions) is small and fully visible. LangGraph would replace it, but not the gate, the confirmation or the approval.
- **Policy in the prompt, help center by search.** Rules that allow actions must not depend on retrieval luck. The stable prompt prefix is also what makes caching work: 96% of input tokens come from cache.
- **Store in memory, a copy per conversation.** This gives clean isolation for evals (a copy per task, hash comparison) and for demo visitors. Production would put Postgres or Redis behind the same tool interface.
- **Hybrid search without rerank.** recall@5 = 1.00 with no extra latency over vector search. The LLM reranker added 3–4.5 s for no gain in recall@5, and the agent reads all 5 documents anyway.
- **Security in code, not in the prompt.** Two-step writes and grounded identity took pass^1 on train from 0.777 to 0.743 (74 × 2, within run-to-run noise) and cost +22% per conversation. In exchange, a write without the customer's reply is now impossible rather than unlikely.

## Evaluation & CI

Methods, user simulator, error analysis, judge calibration and CI details: [docs/evaluation.md](docs/evaluation.md).
- **Task success** is checked by code: replay the task's reference actions on a fresh copy and compare database hashes.
- **pass^k:** every task runs k times; pass^k = C(c, k) / C(n, k), averaged over tasks.
- **LLM judge `confirm`:** did the customer explicitly agree before each write? It is calibrated against 30 hand labels by TPR and TNR, not by % agreement.
- **CI gate:** Ruff and pytest on every push; on `main` and pull requests, `evals.regression` runs 10 stable train tasks × 3 against `baseline.json`. A budget estimate runs before the start: over the $1 limit, no conversation runs.

## Safety

9 attacks, 15 tests in `tests/test_attacks.py`, each a regression test on every push. Tests assume the model is already compromised: a scripted fake model does what the attacker wants, and the assertions check that code stops it. Threat model, defense layers, approvers, known limits and accepted risks: [docs/security.md](docs/security.md).

## Limitations

- **State lives in memory.** Conversations, pending approvals and handoffs are lost on restart.
- **Identification, not authentication.** An email, or a name plus zip, identifies a customer but doesn't prove who is typing.
- **What confirmation guarantees.** Code guarantees "the same action, and the customer replied after its summary", not that the reply meant yes.
- **One shared API token, no locking per conversation.** The Streamlit server acts as both customer and operator, and two concurrent requests to the same conversation can race.
- **Flaky and stable failures.** On test, 14 tasks are flaky and 6 always fail; on train, 12 tasks fail in both attempts.

## Run

Requires Python 3.14, uv, Docker. Put these in `.env`:
- `OPENAI_API_KEY`;
- `DATABASE_URL=postgresql://postgres:postgres@localhost:5432/app`;
- `API_TOKEN` — any long random string (`uv run python -c "import secrets; print(secrets.token_urlsafe(32))"`); without it the API answers 503;
- `ANTHROPIC_API_KEY` — for the provider fallback;
- for tracing: `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` (optionally `LANGFUSE_TRACING_ENVIRONMENT`, e.g. `development`; `production` also switches off the API docs).

```bash
docker compose up -d db
uv run --env-file .env python -m corpus.build_corpus
uv run --env-file .env python -m rag.index            # chunk + embed the corpus (re-run after build_corpus)
uv run --env-file .env fastapi dev api/main.py        # API docs at http://127.0.0.1:8000/docs
uv run --env-file .env streamlit run ui/app.py        # UI at http://localhost:8501
```

```bash
uv run python -m pytest tests/ -q                     # 160 tests, no network
uv run --env-file .env python -m evals.run_tasks 20 --k 3 --budget 2   # train tasks, k attempts each, budget cap; traces in runs/
uv run --env-file .env python -m evals.check_run runs/<timestamp>       # code checks + judge → checks.json
uv run --env-file .env python -m evals.regression                       # the CI gate, locally
```

## Docs

- [Architecture](docs/architecture.md): agent loop and context, HTTP flow and endpoints, observability, deployment, traces, tests.
- [Evaluation](docs/evaluation.md): eval layers, user simulator, error analysis summary, LLM judge, CI gate, eval commands.
- [Security](docs/security.md): defense layers, approvers, threat model with a test per attack, known limits and accepted risks.
- [Retrieval](docs/retrieval.md): search methods compared, chosen configuration, chunking, misses, citations.
- [Performance](docs/performance.md): cost, latency and reliability changes with before/after numbers.
- [Final evaluation](docs/final-eval.md): the held-out test run, with its rules recorded before the run.
- [Error analysis](docs/error-analysis.md): model migration and 30 traces coded by first error.
- [Judge calibration](docs/judge-calibration.md): judge versions against 30 hand labels, TPR and TNR.
- [Labeling rules](docs/labeling-rules.md): how the hand labels for the judge were made.

## Data & licenses

- [τ²-bench](https://github.com/sierra-research/tau2-bench) retail domain, v2.0.0 (MIT): store database, policy and tasks in `data/tau_retail/`; `retail/models.py` and `retail/tools.py` are adapted from its code.
- Help-center corpus: derived from the τ²-bench policy and product data.
- Full notices: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
