# AI Customer Resolution Agent
 
A transactional support agent for an online store: it looks up customers and orders, answers policy questions, and cancels, returns or exchanges orders — with human approval and measurable reliability.
 
## Status
 
- ✅ Store environment: τ-bench retail database, 16 ported tools, gold-action replay
- ✅ Help-center corpus in Postgres: policy sections + product catalog
- ✅ Baseline evals: intent, retrieval, task success, latency, cost
- ✅ Retrieval: paragraph chunking + OpenAI embeddings in pgvector, hybrid search (RRF over full-text and vector); LLM reranking evaluated and rejected
- ✅ Agent: store policy in the system prompt, help-center search with cited answers, a `call_reason` on every tool call
- ✅ Eval runs: one trace (full transcript) per task, 5 tasks in parallel
- ✅ Safety: authentication and ownership gate, dry run + human approval for every write, decisions applied exactly once, step limit and handoff to a human; HTTP API with pause/resume for approvals; 22 unit tests without network
- ⏳ Planned: error analysis and a policy-compliance judge, deployment with tracing, voice channel
 
## Architecture
 
```mermaid
flowchart LR
    C[Customer<br/>chat / voice] --> API[FastAPI<br/>/chat · /approvals · /handoffs]
    API --> A[Agent loop<br/>policy in system prompt]
    A <--> L[LLM<br/>OpenAI]
    A --> G{Gate<br/>auth + ownership}
    G --> T[Store tools<br/>τ retail, in memory]
    G --> W[Write tools<br/>dry run on a copy]
    W --> O[Human operator<br/>approve / reject]
    O --> T
    A -.handoff.-> O
    A --> S[search_help_center]
    S --> R[Hybrid retrieval<br/>full-text + vector · RRF]
    R --> P[(Postgres + pgvector<br/>docs · chunks · embeddings)]
    E[Eval harness<br/>customer simulator + DB hash] --> A
    E --> X[Traces<br/>one JSON per task]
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
- Small corpus (7 policy sections + 50 products), so recall@5 is optimistic.
 
## Retrieval
 
Help-center corpus: 7 policy sections + 50 product cards (57 documents, ~14k tokens), indexed as chunks with `text-embedding-3-small` embeddings in pgvector. Evaluated on 31 customer-style questions, each with one gold document. Metrics are document-level: retrieved chunks are mapped to their parent document and deduplicated before scoring.
 
| Method | recall@1 | recall@5 | MRR | p50 latency |
|---|---|---|---|---|
| Full-text (Postgres FTS, OR + `ts_rank`) | 0.65 | 0.94 | 0.74 | ~0 ms |
| Vector · `doc` (whole documents) | 0.71 | 0.97 | 0.81 | ~250 ms |
| Vector · `para` (paragraph chunks) | 0.77 | 0.97 | 0.83 | ~250 ms |
| **Hybrid (RRF: full-text + vector · `para`)** | 0.68 | **1.00** | 0.78 | ~250 ms |
| Hybrid + LLM rerank (gpt-4.1-mini, top-10) | 0.81 | 0.94 | 0.86 | ~3,000 ms |
 
**Chosen configuration: hybrid (RRF), no rerank. The top-5 documents go to the agent.**
- The agent reads all 5 documents, so recall@5 matters more than the order inside the top-5: the agent's LLM effectively does the reranking.
- Hybrid is the only method with recall@5 = 1.00, at the same latency as vector search (full-text adds ~0 ms).
- Full-text covers vector search's blind spot — exact tokens such as product names and IDs — which this question set underrepresents.
- Rerank: +1 question at recall@1, −1 at recall@5, +2.7 s per query. Not worth it, especially for voice (~1.5 s budget per turn).
 
**How it works**
- Hybrid: full-text and vector search each return their top-20 documents; Reciprocal Rank Fusion scores every document as the sum of `1 / (60 + rank)` over both lists. Ranks are comparable across methods while raw scores (`ts_rank`, cosine distance) are not. `k = 60` is the standard value and was not tuned.
- Rerank: gpt-4.1-mini reorders the hybrid top-10 (structured output, `temperature=0`); on an empty answer it falls back to the hybrid order.
 
**Chunking choice: `para`.** Policy sections are split by paragraphs up to 500 characters, with the section title prepended to every chunk; product cards stay whole.
- Why: best recall@1 and MRR at the same latency (one embedding call either way). Policy sections mix several rules, so smaller chunks match specific questions more precisely.
- Why 500: sections average ~930 characters, so a 1,000-character limit would barely split them.
- Caveat: the gap vs `doc` is 2 questions out of 31.
 
**Findings**
- recall@5 is saturated on this small corpus; recall@1 and MRR are what separate the methods.
- Vector search ranks the right document higher rather than finding more documents: recall@1 goes from 0.65 to 0.77.
- Hybrid trades ranking for coverage: recall@5 reaches 1.00, but recall@1 drops from 0.77 to 0.68. In all 3 regressions full-text missed a customer synonym ("stop" vs "cancel", "send back" vs "return") and gave a second RRF vote to a lexically similar document. RRF rewards agreement, and the agreement formed around the wrong document.
- The LLM reranker fixed those 3 regressions, but it prefers specific documents over generic sections (*Domain basic*) and pushed two gold documents out of the top-5.
- Vector latency is dominated by the OpenAI embedding call (~250 ms, varies with the network); full-text search runs locally in ~0 ms; reranking adds an LLM call (~2.7 s).
 
**Misses**
- Full-text fails on synonyms ("send back" vs "return") and on term-frequency bias ("address" is frequent in *Modify pending order*, rare in *Overview*).
- Several misses have a generic section as gold (*Domain basic*, *Generic action rules*) while a specific document (*T-Shirt* card, *Exchange delivered order*) is also a reasonable answer. Single-gold labels undercount; multiple gold documents per question would be fairer.
 
**Considered, not done**
- HNSW index: exact search over ~120 chunks is fast and has perfect recall; an approximate index pays off only at much larger scale.
- Metadata filter (`kind = policy`): needs a query router to be measured honestly; without one the filter relies on knowing the gold document's kind.
- Field boosting (title A / body B): full-text failures are synonym-driven, and boosting doesn't address them.
- Tuning RRF `k` or weights: the 31 questions have no train/test split, so tuning would fit the answers.
 
**Caveats**
- n = 31: one question ≈ 3 percentage points, so a one-question difference is noise.
- Questions were generated by an LLM from their gold documents and checked by hand.
- The whole corpus would fit in a prompt; RAG is here for a growing knowledge base and measurable retrieval.
 
## Agent
 
A hand-rolled tool-calling loop on OpenAI Chat Completions (`gpt-4.1-mini`, up to 10 steps per turn) with the 16 ported store tools plus `search_help_center` (hybrid retrieval, top-5 documents with title and text).
 
### What goes into the context
 
| What | Where | Why |
|---|---|---|
| Role and answer rules | system prompt, `<rules>` | Needed on every step |
| Store policy | system prompt, `<policy>` | Rules for actions must not depend on retrieval luck |
| Help center | `search_help_center` tool | Large, needed only sometimes |
| Customer and order data | `find_*` / `get_*` tools | Changes over time, loaded on demand |
| Tool results | compact JSON | Fewer tokens on every step |
 
### Design decisions
 
- **Rules in code where possible.** `parallel_tool_calls=False` enforces the policy's "one tool call at a time" instead of asking for it in the prompt. The same idea drives the safety layers below.
- **Every tool call explains itself.** Each tool schema gets a required `call_reason` argument ("one short sentence: why you call this tool now"). The loop strips it before running the tool and keeps it in the transcript. It is not called `reason` because `cancel_pending_order` already has a `reason` argument; a name clash now fails at import time.
- **The policy never reaches the simulator.** The system prompt is prepended at call time and is not stored in the shared conversation history.
- **Cited help-center answers.** General policy and product answers end with `Sources: [Title]`, using only titles returned by the tool. A concrete output format worked where a generic "cite your sources" instruction was ignored.
- **One deviation from the τ policy:** general questions about store policies or products do not require authentication (public information); anything about a specific customer, order or account does.
 
**Considered, not done**
- MCP server for `search_help_center`: there is one consumer today, and the store tools work on a per-task in-memory database copy. It pays off once the voice agent reuses the tools; they are plain functions, so wrapping them is a small change.
- Compaction, note-taking, sub-agents: τ conversations are short.
 
### Results: policy + help center vs baseline
 
Custom evals based on τ-bench (retail), 20 train tasks, customer simulator gpt-4.1, agent gpt-4.1-mini.
 
| Config | Run 1 | Run 2 | Mean | p50 agent turn | $/conversation |
|---|---|---|---|---|---|
| Baseline (Day 20): no policy, no search | 70% | 70% | 70% | 3.3 s | 0.020 |
| Policy in prompt + `search_help_center` | 55% | 70% | 62.5% | 3.0 s | 0.032 |
 
- Run-to-run spread (55–70%) is larger than the difference to the baseline: with n = 20 (one task = 5 pp) there is no measurable change in task success.
- Failed in both runs: 11, 15, 20, 23. Fixed vs baseline: 8, 21. New stable failures: 11, 15.
- 11 and 15: the agent does not look through the customer's orders. In 11 it asks for order ids instead of calling `get_user_details`; in 15 it takes the first matching order without checking its status.
- Task 11 is also a simulator error: its scenario has no order ids, but the simulator invented them. Fix before the next full run: the simulator must say "I don't know" for facts outside its instructions.
- Task success checks only the final DB state and does not reward policy compliance (e.g. authentication). A policy-compliance judge comes next.
- Cost per conversation +60%: the policy is sent with every LLM call (prompt caching later).
- Latency is not a fair comparison: the baseline ran tasks one by one, these runs use 5 in parallel.
 
### Citations
 
10 help-center questions from the retrieval set, one agent turn each, checked in code.
 
| Check | Citation rule in the system prompt only | + reminder in the search result (2 runs) |
|---|---|---|
| Called `search_help_center` | 8/10 | 8/10 |
| Answer cites at least one title | 1–3/10 | 8/10 |
| Every cited title was returned by the search | 1–3/10 | 8/10 |
| The gold document is cited | 0–3/10 | 5/10 |
 
- With the rule only in the system prompt, the agent answered correctly but usually dropped the `Sources` line:
  the rule sits ~7k characters before the answer. Repeating it in the search result, next to the articles,
  fixed it: every answer that used the search now cites, and no citation is invented.
- The 2 answers without a search are not failures: a product question answered with live data from
  `get_product_details`, and a policy question answered from the policy in the system prompt.
- The gold document is cited in 5/10: in the misses the agent cites a different article than the single gold one,
  likely the single-gold issue noted in Retrieval (not checked per question).
 
### Traces
 
- Every eval run writes `runs/<timestamp>/<task_id>.json` — result, token usage, latencies and the full transcript, including every tool call with its `call_reason` — plus `summary.json` with the run's metrics, model and failed task ids. `runs/` is not committed.
- Tasks run 5 in parallel: each task works on its own copy of the store, and a failing task is recorded as a failure instead of stopping the run.
 
## Safety
 
The model proposes, code checks, a human approves. A rule in the prompt is a request; a check in code is a guarantee.
 
**What we protect against**
- Model mistakes: a wrong order id, an action the policy does not allow, a loop of tool calls.
- Manipulation: a customer asking for another customer's data or for an action outside the policy.
- Repeats: a double click or a network retry must not apply the same action twice.
 
### Layers, in order
 
| # | Layer | What it does | Where |
|---|---|---|---|
| 1 | Authentication | Any tool with a `user_id` or `order_id` argument needs an identified customer. The `user_id` is set by code after `find_user_id_by_email` / `find_user_id_by_name_zip` succeeds, never by the model. One customer per conversation. | `agent/gate.py` |
| 2 | Ownership | The order or profile must belong to that customer — for reads as well as writes. A missing order and someone else's order return the same error, so the model cannot probe other customers' orders. | `agent/gate.py` |
| 3 | Eligibility (dry run) | A write tool first runs on a deep copy of the store. If the τ tool rejects it (wrong status, reason or payment method), the error goes back to the model and no human is asked. Otherwise the diff becomes the preview. | `agent/approval.py` |
| 4 | Human approval | The operator sees the tool, its arguments and the preview, and approves or rejects. Only an approved write touches the real store; a rejection tells the model not to retry. | `agent/approval.py`, `api/main.py` |
| 5 | Exactly once | An approval is decided once; a second decision returns 409. The store's status machine also rejects repeated actions (a cancelled order cannot be cancelled again). | `api/main.py` |
| 6 | Step limit and handoff | The model's `transfer_to_human_agents`, or 10 tool steps without a reply, creates a `Handoff` ticket (reason, summary, customer). The agent stops answering in that conversation; the ticket lands in the operator inbox. | `agent/loop.py`, `agent/handoff.py` |
 
**Approvers.** Approval is a small protocol with one method, `decide(request) -> bool`, and three implementations:
- `AutoApprove` — evals, so task success stays comparable with τ, which has no approval step;
- `ConsoleApprover` — `scripts/ask_agent.py`, asks in the terminal;
- `DeferredApprover` — HTTP: never decides on the spot, pauses the turn instead.
 
### HTTP flow
 
```mermaid
sequenceDiagram
    participant C as Client
    participant API as FastAPI
    participant A as Agent loop
    participant O as Operator
    C->>API: POST /chat {message}
    API->>A: agent_turn (DeferredApprover)
    A->>A: gate → dry run OK → pause (session.pending)
    A-->>API: approval request
    API-->>C: {approval: {id, tool, args, preview}}
    O->>API: POST /approvals/{id} {approved}
    API->>A: resume: dry run again, apply or reject
    A-->>API: reply
    API-->>O: {reply}
```
 
| Endpoint | What it does |
|---|---|
| `POST /chat` | `{conversation_id?, message}` → a reply or an approval request. 404 for an unknown conversation; 409 while an approval is pending or after a handoff. |
| `POST /approvals/{id}` | `{approved}` → the agent finishes the paused tool call and continues. 404 for an unknown id; 409 if already decided. |
| `GET /handoffs` | Operator inbox: one ticket per handed-off conversation. |
 
**Design decisions**
- **Pause, don't block.** An HTTP request cannot wait for a human. When a write needs approval, the loop stores a bookmark (`tool_call_id` + request) in the session and returns; `resume` adds the tool result for that call and continues the turn. This relies on `parallel_tool_calls=False`: with one tool call per message, the bookmark is a single call id.
- **Check again on resume.** The dry run runs again when the decision arrives: the order may have changed while the human was deciding (time-of-check vs time-of-use).
- **The loop marks, the API files.** The loop only sets `session.handoff`; the API puts the ticket into the inbox. The loop does not know the conversation id, and evals need no inbox, so the same loop serves evals, the CLI and HTTP.
- **A code-built handoff summary.** The step-limit branch is a failure path; a summary built from the last customer message always works and costs nothing, unlike another LLM call.
- **Sync endpoints.** Endpoints are plain `def`, so FastAPI runs them in a thread pool and the sync OpenAI client blocks only its own thread, not the event loop.
 
### Results: with safety layers
 
Custom evals based on τ-bench (retail), 20 train tasks, writes approved by `AutoApprove`.
 
| Config | Run 1 | Run 2 | Gate denials | Handoffs | p50 agent turn | $/conversation |
|---|---|---|---|---|---|---|
| Baseline (Day 20): no policy, no search | 70% | 70% | — | — | 3.3 s | 0.020 |
| Policy in prompt + `search_help_center` | 55% | 70% | — | — | 3.0 s | 0.032 |
| **+ safety layers** | **75%** | **75%** | 0 / 40 | 2 / 40 | 2.9 s | 0.030 |
 
- **The safety layers do not break honest flows:** no drop in task success, same cost and latency. The rise to 75% is within the noise seen before (2–3 tasks).
- **0 gate denials in 40 conversations:** on honest tasks the agent authenticates first and stays within the customer's data. The gate is a safety net; unit tests cover it now, adversarial tests come later.
- **2 handoffs, both in task 10,** which passes in both runs: the policy expects a transfer there.
- Failed in both runs: 11, 20, 22. Tasks 15 and 23 now pass in both runs (cause not verified).
- **Task 0 (single-run check):** the simulator broke its own scenario. It was told "no clicky RGB full-size keyboard → choose no backlight", but asked for a white backlight instead, and the agent agreed. A simulator fix comes before the next full run; it is not applied here, to keep this comparison to one change.
 
### Limitations
 
- **State lives in memory:** conversations, pending approvals and handoffs are lost on restart, and with two instances an approval could reach an instance that never saw the conversation. Fine for a single-instance demo; production needs Postgres or Redis.
- **Operator endpoints are not authenticated:** on a public URL anyone could call `/approvals/{id}` and approve their own refund. They must be protected (e.g. an operator token) before the API is exposed.
- **No locking per conversation:** two concurrent requests to the same conversation can race.
- **Each API conversation gets its own copy of the store:** demo data stays clean, but changes are not shared between conversations.
- **The preview prints whole changed fields** (e.g. the full payment history); it should show only what was added.
- **Evals approve everything automatically:** they measure the agent, not the approval flow; the reject and pause paths are covered by unit tests.
 
### Tests
 
22 tests, no network: a `FakeClient` replays scripted model responses instead of calling OpenAI.
 
| File | Covers |
|---|---|
| `tests/test_gate.py` | authentication required, other customer's order and profile denied, own order allowed, one customer per conversation |
| `tests/test_approval.py` | approve changes the store, reject keeps it, an ineligible action never reaches a human, the preview shows the change |
| `tests/test_pause_resume.py` | a write pauses the turn; resume with approve applies it, with reject keeps the store |
| `tests/test_handoff.py` | the transfer tool and the step limit both create a handoff ticket |
| `tests/test_api.py` | pause over HTTP, approve and reply, second decision → 409, chat while pending → 409, unknown approval → 404, handoff reaches the inbox and blocks the chat |
| `tests/test_search.py` | RRF ranks documents found by both lists higher |
 
## Data
 
- [τ²-bench](https://github.com/sierra-research/tau2-bench) retail domain, v2.0.0 (MIT): store database, policy, tasks. Only the data is used; tools are ported to plain Python functions.
- [Bitext customer support dataset](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) (CDLA-Sharing-1.0): 297-row stratified sample in `data/bitext_sample.jsonl`.
 
## Run
 
Requires Python 3.14, uv, Docker. Put `OPENAI_API_KEY` and `DATABASE_URL=postgresql://postgres:postgres@localhost:5432/app` in `.env`. For tracing, also add `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_BASE_URL` (optionally `LANGFUSE_TRACING_ENVIRONMENT`, e.g. `production`); without them tracing is off and everything else works.
 
```bash
docker compose up -d db
uv run --env-file .env python -m corpus.build_corpus
uv run --env-file .env python -m rag.index            # chunk + embed the corpus (re-run after build_corpus)
uv run --env-file .env python -m evals.gold_replay    # sanity check of the ported tools
uv run --env-file .env python -m evals.retrieval      # full-text, vector, hybrid, rerank (~2 min)
uv run --env-file .env python -m evals.run_tasks 20   # task success on train tasks, saves traces
uv run --env-file .env python -m evals.baseline       # intent, retrieval and task metrics for the current agent
uv run python -m pytest tests/ -q                     # 22 unit tests, no network
```
 
Run the API (docs at http://127.0.0.1:8000/docs):
 
```bash
uv run --env-file .env fastapi dev api/main.py
```
 
Inspect the agent:
 
```bash
uv run --env-file .env python -m scripts.ask_agent "Can I return a delivered item?"  # one question, prints tool calls; asks you before any write
uv run --env-file .env python -m scripts.run_one_task 0                             # one task with the full transcript
uv run python -m scripts.show_trace runs/<timestamp>/<task_id>.json                 # replay a saved trace
```
 