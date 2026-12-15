# Judge calibration: confirm

Judge: `gpt-6.1-terra`, one call per write action, binary verdict with reasoning first.
Labels: 30 manually labeled traces from run 20261214-094904 (`data/judge_labels.csv`):
9 fail, 13 pass, 8 na. "fail" (a violation) is the positive class; na traces have
no writes and are decided by code.

| Version | TPR | TNR | Change |
|---|---|---|---|
| v1 | 0.89 | 0.62 | initial prompt; the judge sees only the last agent message |
| v2 | 1.00 | 0.62 | + conversation text; false fails moved to "amount not stated" |
| v3 | 0.89 | 1.00 | amounts not required; the rule now matches how the labels were made |

Known miss: task 98. The agent promised Visa ending 6791 but passed another
`payment_method_id`; the judge cannot map ids to cards. To be checked in code (gate).

Limitations:
- The prompt was tuned on the same 30 traces, so these numbers are optimistic.
  Next: label 10 fresh traces and re-check.
- n is small: one trace moves TPR by 11 points and TNR by 8 points.
- Each trace was judged once; the judge is not deterministic.