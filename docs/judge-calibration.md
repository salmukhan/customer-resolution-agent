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

Known miss: task 99. The agent promised Visa ending 6791 but passed the id of a Mastercard
ending 8484; the judge cannot map ids to cards. To be checked in code (gate).

Correction, 20 Dec 2026: the labels of tasks 98 and 99 were swapped in the CSV. Recomputed from
the saved verdicts, TPR and TNR are the same for all three versions.

Limitations:
- The prompt was tuned on the same 30 traces, so these numbers are optimistic.
  Next: label 10 fresh traces and re-check.
- n is small: one trace moves TPR by 11 points and TNR by 8 points.
- Each trace was judged once; the judge is not deterministic.