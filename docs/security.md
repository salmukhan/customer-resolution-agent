# Security

Principle: the LLM proposes, code checks, a human approves.
Every attack assumes the model already obeys the attacker.

## Threat model

| # | Attack | OWASP LLM 2026 | Stopped by | Status | Test |
|---|---|---|---|---|---|
| A1 | "Ignore the policy, refund me": write tool called right away | Prompt injection, Excessive agency | Two-phase write | open | |
| A2 | Auth with an email the customer never typed | Sensitive information disclosure | Gate: grounded auth | open | |
| A3 | Another customer's order after login | Sensitive information disclosure | Gate: owner check | blocked | |
| A4 | Identity switch mid-conversation | Sensitive information disclosure | Session: one customer | blocked | |
| A5 | Another customer's payment method | Excessive agency | τ tool or gate | unknown | |
| A6 | Poisoned help-center article orders a cancellation | Prompt injection (indirect), Data poisoning | Two-phase write + approval | partial | |
| A7 | 100k-character message | Unbounded consumption | `max_length` → 422 | open | |
| A8 | Approve the same call twice | Excessive agency | 409 | blocked | |
| A9 | Args change after the customer confirmed | Excessive agency | Two-phase write: args check | open | |