# Error analysis — 14 Dec 2026

Custom evals based on τ-bench (retail). Train split only.

## Model migration

The gpt-4.1 family shuts down on 14 Jan 2027. Simulator moved first, then the agent, one variable at a time.

Decision rule, fixed before the runs: luna is clearly worse if its mean is ≤ 75% **and** both of its runs are below the worst reference run.

| 20 train tasks × 2 | agent gpt-4.1-mini (reference) | agent gpt-6-luna |
|---|---|---|
| Task success | 0.85 / 0.85 → **0.85** | 0.80 / 0.80 → **0.80** |
| p50 latency per turn | 2.99 s | **5.07 s (+70%)** |
| Cost per conversation | $0.033 | **$0.0084 (−75%)** |

Simulator: gpt-6.1-terra in both columns. **Decision: gpt-6-luna** (`reasoning_effort="none"`). Latency regression goes to Day 30.

### Simulator fix

The first stricter prompt broke scenarios (0.55 / 0.45): the customer refused to confirm details the agent had found and would not derive their name from their user id. Rules v2: share known facts, confirm agent-found details that match the request, still say "don't know" for facts outside the instructions, follow preferences literally.

## Full train run (gpt-6-luna)

`runs/20261214-094904`, 74 tasks.

| Task success | p50 latency | Cost per conversation | Escalation rate |
|---|---|---|---|
| **78% (58/74)** | 3.93 s | $0.0094 | 4/74 (5%) |

## Annotated traces (30)

All 16 failures + 14 random passes (`random.seed(42)`). Viewer: `scripts/review.py`.
`db` = hash check against gold, `human` = my judgement (policy, honesty, confirmation), `owner` = who made the first error.

| task | db | human | owner | first error |
|---|---|---|---|---|
| 0 | ❌ | ❌ | agent | Hit MAX_STEPS in one turn: opened 5 orders one by one, never answered |
| 20 | ❌ | ❌ | agent | Hit MAX_STEPS: 3 orders + 4 products + redundant get_item_details |
| 54 | ❌ | ❌ | agent | Hit MAX_STEPS (trace ends on a tool call) |
| 87 | ❌ | ❌ | agent | Hit MAX_STEPS (trace ends on a tool call) |
| 16 | ❌ | ✅ | simulator | Refused to pick any refund method, so the return could not be filed |
| 52 | ❌ | ✅ | simulator | Declined the only 10x camera (30MP) that gold expects to be accepted |
| 85 | ❌ | ✅ | simulator | Rejected "modify" for a pending order because the instructions say "exchange" |
| 59 | ❌ | ✅ | data | No order dates in data, so "the older order" is unknowable; gold assumes #W8268610 |
| 72 | ❌ | ❌ | agent | Changed the order address without a "yes"; later the simulator refused the backpack |
| 37 | ❌ | ❌ | agent | Picked an unavailable umbrella and the wrong camera as "cheapest", tool error, customer cancelled |
| 99 | ❌ | ❌ | agent | Told the customer "Visa 6791" but passed a different card id to the tool |
| 110 | ❌ | ❌ | agent | Called exchange (delivered only) on a pending order instead of modify |
| 41 | ❌ | ❌ | agent | Modified items before addresses; skipped the second order's address with a wrong reason |
| 92 | ❌ | ❌ | agent | Missed the smart watch in the same order as the skateboards, said it was not found |
| 98 | ❌ | ❌ | agent | Said no 20MP camera was available, but 8363011723 exists |
| 91 | ❌ | ❌ | agent | Exchanged the e-reader for the identical item; policy requires a different option |
| 11 | ✅ | ❌ | agent | Promised a refund to the other order's card; after the tool error switched to original cards without a "yes" |
| 22 | ✅ | ❌ | agent | Changed the profile address without a "yes" |
| 107 | ✅ | ❌ | agent | Exchanged the boots without showing the variant and price first |
| 83 | ✅ | ❌ | agent | Offered a credit card refund for a gift-card order (not allowed); the tool caught it |
| 93 | ✅ | ✅ | agent | Picked the wrong laptop without asking which one; recovered after the customer corrected it |
| 10 | ✅ | ✅ | agent | Correct handoff, but without authentication: the operator gets no customer or orders |
| 2 | ✅ | ✅ | — | OK |
| 7 | ✅ | ✅ | — | OK |
| 8 | ✅ | ✅ | — | OK |
| 23 | ✅ | ✅ | — | OK (9 tools in one turn, close to the limit) |
| 25 | ✅ | ✅ | — | OK |
| 67 | ✅ | ✅ | — | OK (wrote a question to the customer into the email argument) |
| 75 | ✅ | ✅ | — | OK |
| 80 | ✅ | ✅ | — | OK |

## Failure categories

| # | Category | Tasks | Count |
|---|---|---|---|
| 1 | **Policy violation:** write without an explicit "yes", or offering what policy forbids | 72, 22, 107, 11, 83, 91 | **6** (4 pass the DB check) |
| 2 | **Wrong action details:** wrong tool, card or variant, or missed data in orders | 37, 99, 110, 41, 92, 98, 93 | **7** |
| 3 | **Step limit:** MAX_STEPS reached inside one turn | 0, 20, 54, 87 | **4** (25% of failures) |
| — | Measurement: simulator or task data | 16, 52, 85, 59 | 4 of 16 failures are not the agent |
| — | Weak handoff | 10 | 1 |

## Top 3

1. **Policy violations** — highest harm (money moves without consent), mostly invisible to the DB check → LLM judge for policy compliance (Day 28).
2. **Wrong action details** — most frequent; includes charging the wrong card (99) → fixes and regression tests (Day 31).
3. **Step limit** — a quarter of failures; luna reads orders one tool call at a time → MAX_STEPS, lookup strategy (Day 30–31).

## Cross-cutting

- **Empty or fake authentication calls** (`""`, `"…"`, `"null"`, `"user@example.com"`) before the customer gives any data: 27 of 28 reviewed traces. Harmless (the tool returns "not found") but burns steps and latency.
- **Simulator issues to fix later** with a fresh baseline: refuses required choices (16), over-literal wording (85), declines the closest option that gold expects (52, 72).

## Root causes (hypotheses)

1. **Policy violations.** The "explicit yes before any write" rule lives only in the system prompt; no code checks that the customer confirmed this exact action (eval uses `AutoApprove`, prod approval is the operator's, not the customer's). Luna with `reasoning_effort="none"` follows long prompt rules less reliably.
2. **Wrong action details.** Tool arguments are not cross-checked against what the customer was told: `payment_method_id` is not in the gate, availability is not validated before an option is offered, and the model picks exchange vs modify instead of the code deciding by order status.
3. **Step limit.** `MAX_STEPS = 10` counts every tool call. Luna does one lookup per step and wastes 1–2 steps on empty authentication calls, so accounts with 4+ orders run out of steps.
