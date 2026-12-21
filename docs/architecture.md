# Architecture

The overview diagram is in the [README](../README.md#architecture).

## Agent

A hand-rolled tool-calling loop on OpenAI Chat Completions (`gpt-6-luna` with `reasoning_effort="none"`, up to 10 tool steps per turn) with the 16 ported store tools plus `search_help_center` (hybrid retrieval, top-5 documents with title and text).

### What goes into the context

| What | Where | Why |
|---|---|---|
| Role and answer rules | system prompt, `<rules>` | Needed on every step |
| Store policy | system prompt, `<policy>` | Rules for actions must not depend on retrieval luck |
| Help center | `search_help_center` tool | Large, needed only sometimes |
| Customer and order data | `find_*` / `get_*` tools | Changes over time, loaded on demand |
| Tool results | compact JSON | Fewer tokens on every step |

### Design decisions

- **Rules in code where possible.** Reads may run in parallel; writes and transfers must be alone in their model message. A pause for approval in the middle of a batch would leave tool calls without results, and one action should mean one operator card.
- **Two-step writes in the prompt too.** The prompt teaches the flow: call the write tool, show the returned summary, call again after the customer agrees. It also says not to ask before the first call, otherwise the customer is asked twice.
- **Every tool call explains itself.** Each tool schema gets a required `call_reason` argument ("one short sentence: why you call this tool now"). The loop strips it before running the tool and keeps it in the transcript. It is a self-report and can lie, so the judge never sees it. It is not called `reason` because `cancel_pending_order` already has a `reason` argument; a name clash fails at import time.
- **The policy never reaches the simulator.** The system prompt is prepended at call time and is not stored in the shared conversation history.
- **Cited help-center answers.** General policy and product answers end with `Sources: [Title]`, using only titles returned by the tool. A concrete output format worked where a generic "cite your sources" instruction was ignored.
- **One deviation from the τ policy:** general questions about store policies or products do not require authentication (public information); anything about a specific customer, order or account does.

**Considered, not done**
- MCP server for `search_help_center`: there is one consumer today, and the store tools work on a per-task in-memory database copy. It pays off once a second channel (voice) reuses the tools; they are plain functions, so wrapping them is a small change.
- Compaction, note-taking, sub-agents: τ conversations are short.

## HTTP flow

```mermaid
sequenceDiagram
    participant C as Customer
    participant API as FastAPI
    participant A as Agent loop
    participant O as Operator
    C->>API: POST /chat (cancel my order)
    API->>A: agent_turn
    A->>A: gate → dry run → proposal saved
    API-->>C: summary of the change, asks to confirm
    C->>API: POST /chat (yes)
    API->>A: agent_turn
    A->>A: same call again → confirmed → pause
    API-->>O: approval request {id, tool, args, preview}
    O->>API: POST /approvals/{id} {approved}
    API->>A: resume: dry run again, apply or reject
    API-->>C: reply
```

| Endpoint | What it does |
|---|---|
| `GET /health` | Public: `{"status": "ok"}` for the platform health check. |
| `POST /chat` | `{conversation_id?, message}` → a reply or an approval request, plus a `handoff` flag. 404 for an unknown conversation; 409 while an approval is pending or after a handoff; 422 for a message over 2,000 characters; 429 after 20 customer turns; 503 if the model is unavailable (the turn is undone, so the message can be sent again). |
| `POST /approvals/{id}` | `{approved}` → the agent finishes the paused tool call and continues. 404 for an unknown id; 409 if already decided. |
| `GET /handoffs` | Operator inbox: one ticket per handed-off conversation. |

All endpoints except `/health` require the bearer token. FastAPI's `/docs`, `/redoc` and `/openapi.json` are off in production and open without a token in local development.

**Design decisions**
- **Pause, don't block.** An HTTP request cannot wait for a human. When a write needs approval, the loop stores a bookmark (`tool_call_id` + request) in the session and returns. `resume` adds the tool result for that call and continues the turn. A write never shares a model message with other calls, so the bookmark is always a single call id.
- **Check again on resume.** The dry run runs again when the decision arrives: the order may have changed while the human was deciding (time-of-check vs time-of-use).
- **The loop marks, the API files.** The loop only sets `session.handoff`, and the API puts the ticket into the inbox. The same loop serves evals, the CLI and HTTP.
- **A code-built handoff summary.** The step-limit branch is a failure path. A summary built from the last customer message always works and costs nothing, unlike another LLM call.
- **Sync endpoints.** Endpoints are plain `def`, so FastAPI runs them in a thread pool and the sync OpenAI client blocks only its own thread, not the event loop.
- **Deny by default.** All endpoints except `/health` sit on one router with the token dependency, so a new endpoint is protected automatically.

## Observability

Langfuse Cloud (EU), Python SDK v5 (OpenTelemetry-based). Without Langfuse keys tracing is off and everything else works.

| What | Langfuse observation | Details |
|---|---|---|
| Agent turn (`POST /chat`) | `handle-customer-message` — agent, trace root | input: the customer's message; output: the reply or the approval request |
| Decision (`POST /approvals/{id}`) | `resume-after-approval` — agent, trace root | input: tool, arguments and the decision |
| LLM step | `decide-next-step` — generation | model, messages, tokens, cost |
| Tool call | tool observation named after the tool | input: arguments; metadata: `call_reason`; output: the result. A gate denial is a WARNING, a tool error an ERROR, a paused write shows `approval_pending` with the preview |
| Help-center search | `retrieve-help-articles` — retriever | input: the query; output: the article titles; a fallback to full-text is a WARNING |
| Other LLM calls | `embed-texts`, `rerank-documents`, `simulate-customer-reply` | generations |

- **Sessions:** the conversation id is the session id, so every request of a conversation is in one place. The customer's `user_id` is attached as soon as they are identified, even mid-turn.
- **Environments:** `production` (Render), `development` (local), `eval` (each eval task in its own session). Tracing is off in tests and in CI.
- **The agent turn is the trace root,** with the customer's message as input and the reply as output. Automatic argument capture is off for the agent turn and the search: the arguments include the whole store and the database connection.
- **FastAPI's built-in OpenTelemetry tracing is disabled:** once Langfuse sets the global tracer, FastAPI wrapped each endpoint in a span that Langfuse does not export, so the agent root pointed at a missing parent.
- **Buffered traces are flushed on shutdown** (FastAPI lifespan); the start scripts use `exec`, so the stop signal reaches the app.
- **Privacy:** inputs contain names, emails and addresses. The data here is synthetic (τ-bench); real customers would need PII masking before going live.

## Deployment

The services run on Render (Frankfurt), described in `render.yaml` (Blueprint). The database is on Neon (Frankfurt), outside `render.yaml`.

| Resource | What | Environment |
|---|---|---|
| `customer-resolution-api` | FastAPI via `scripts/start_api.sh`, health check `/health` | `API_TOKEN` (generated by Render), `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` (provider fallback), `DATABASE_URL` (Neon connection string, set manually in the Render dashboard, `sync: false`), Langfuse keys, `LANGFUSE_TRACING_ENVIRONMENT=production` |
| `customer-resolution-ui` | Streamlit via `scripts/start_ui.sh` | `API_URL` (public API URL), `API_TOKEN` (taken from the API service by Render) |
| Neon | Postgres 18 + pgvector, Frankfurt, free plan, direct connection (no pooler). Local dev uses Docker Compose (pgvector), CI a pgvector service container | — |

- **One Docker image, two start scripts.** The scripts read `$PORT` (Blueprints don't interpolate variables) and start the app with `exec`.
- **Least privilege:** the UI never sees the OpenAI, Anthropic or Langfuse keys; it knows only the API URL and the token, and reads the synthetic store file read-only for the customer picker.
- **Networking:** free web services can't receive private-network traffic, so the UI calls the API over its public URL; the API reaches Neon over the internet with TLS, not a private network.
- **Corpus:** loaded once from a local machine through Neon's connection string (`db/init.sql`, `corpus.build_corpus`, `rag.index`).
- **Cost guard:** OpenAI and Anthropic keys with monthly spending limits, and 20 customer turns per conversation.

**Free-tier limitations**
- Services sleep after 15 idle minutes; a cold start takes about a minute per service.
- Conversations live in API memory: a restart or sleep clears them, and the UI starts a new conversation.
- The free Neon database doesn't expire; it scales to zero after about 5 idle minutes and wakes in a few hundred milliseconds.

Run the Docker image locally:

```bash
docker build -t customer-resolution .
docker run --rm -p 10000:10000 --env-file .env customer-resolution
```

## Traces

- Every eval run writes `runs/<timestamp>/<task_id>-<attempt>.json` — result, token usage, latencies and the full transcript, including every tool call with its `call_reason` — plus `summary.json` with the split, models, pass^k, cost and latency. `runs/` is not committed.
- Tasks run 5 in parallel: each task works on its own copy of the store, and a failing task is recorded as a failure instead of stopping the run.
- With Langfuse keys set, eval runs are also traced in Langfuse under the `eval` environment.

Inspect the agent:

```bash
uv run --env-file .env python -m scripts.ask_agent "Can I return a delivered item?"  # one question, prints tool calls; asks you before any write
uv run --env-file .env python -m scripts.run_one_task 0                             # one task with the full transcript
uv run python -m scripts.show_trace runs/<timestamp>/<task_id>-<attempt>.json       # replay a saved trace
```

## Tests

160 tests, no network: a `FakeClient` replays scripted model responses (or raises scripted errors) instead of calling OpenAI; the fallback provider is "down" by default; tracing is off.

| Area | Covers |
|---|---|
| API | Token on every endpoint (401, fail closed with 503), turn limit (429), message length (422), pause over HTTP, approve and reply, 409 on a second decision or while pending, unknown approval (404), a model error → 503 with the turn undone |
| Gate | Authentication required, identity values grounded in customer messages (in any letter case), other customer's order or profile denied, one customer per conversation |
| Writes | Dry run, two-step confirmation (including no self-confirmation and two proposals in one turn), approve and reject, pause and resume |
| Attacks | `tests/test_attacks.py`: the fake model does what the attacker wants; the assertions check that code stops it |
| Handoff | The transfer tool and the step limit both create a ticket |
| Tools | Every tool is classified as read or write; `calculate` parses with `ast` and rejects `**`, long input and other syntax |
| Retrieval | RRF ranking, help-center search input and truncation |
| Evals tooling | Code checks, judge and majority vote, calibration, pass^k, budget |
| Reliability | Provider fallback |
| Demo UI | Featured customers exist in the store database; example messages are built from the picked customer's real orders |
