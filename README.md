# AI Customer Resolution Agent
 
A transactional support agent for an online store: it looks up customers and orders, answers policy questions, and cancels, returns or exchanges orders — with human approval and measurable reliability.
 
## Status
 
- ✅ Store environment: τ-bench retail database, 16 ported tools, gold-action replay
- ✅ Help-center corpus in Postgres: policy sections + product catalog
- ✅ Baseline evals: intent, retrieval, task success, latency, cost
- ✅ Retrieval: paragraph chunking + OpenAI embeddings in pgvector, hybrid search (RRF over full-text and vector); LLM reranking evaluated and rejected
- ⏳ Planned: policy-aware agent with help-center search, human approval for write actions, deployment, voice channel
 
## Architecture
 
```mermaid
flowchart LR
    C[Customer<br/>chat / voice] --> A[Agent loop]
    A <--> L[LLM<br/>OpenAI]
    A --> T[Store tools<br/>τ retail, in memory]
    A -.-> S[search_help_center<br/>planned]
    S -.-> R[Hybrid retrieval<br/>full-text + vector · RRF]
    R --> P[(Postgres + pgvector<br/>docs · chunks · embeddings)]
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

## Agent: what goes into the context

| What | Where | Why |
|---|---|---|
| Role and answer rules | system prompt, `<rules>` | Needed on every step |
| Store policy | system prompt, `<policy>` | Rules for actions must not depend on retrieval luck |
| Help center | `search_help_center` tool | Large, needed only sometimes |
| Customer and order data | `find_*` / `get_*` tools | Changes over time, loaded on demand |
| Tool results | compact JSON | Fewer tokens on every step |

Considered, not done: compaction, note-taking, sub-agents — τ conversations are short.
 
## Data
 
- [τ²-bench](https://github.com/sierra-research/tau2-bench) retail domain, v2.0.0 (MIT): store database, policy, tasks. Only the data is used; tools are ported to plain Python functions.
- [Bitext customer support dataset](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) (CDLA-Sharing-1.0): 297-row stratified sample in `data/bitext_sample.jsonl`.
 
## Run
 
Requires Python 3.14, uv, Docker. Put `OPENAI_API_KEY` and `DATABASE_URL=postgresql://postgres:postgres@localhost:5432/app` in `.env`.
 
```bash
docker compose up -d db
uv run --env-file .env python -m corpus.build_corpus
uv run --env-file .env python -m rag.index           # chunk + embed the corpus (re-run after build_corpus)
uv run --env-file .env python -m evals.gold_replay   # sanity check of the ported tools
uv run --env-file .env python -m evals.retrieval     # full-text, vector, hybrid, rerank (~2 min)
uv run --env-file .env python -m evals.baseline      # all baseline metrics (~25 min)
```
 