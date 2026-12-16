"""Run the CI task set against evals/baseline.json: python -m evals.regression"""

import json
import sys
from pathlib import Path

from evals.budget import BudgetExceeded
from evals.compare import compare
from evals.run_tasks import task_metrics

BASELINE = Path(__file__).resolve().parent / "baseline.json"


def main() -> int:
    baseline = json.loads(BASELINE.read_text())
    try:
        summary = task_metrics(task_ids=baseline["ci_task_ids"], k=baseline["k"])
    except BudgetExceeded as e:
        print(e)
        return 2
    if summary["budget_exceeded"]:
        print("budget exceeded")
        return 2
    problems = compare(baseline, summary)
    for p in problems:
        print(f"REGRESSION: {p}")
    print("OK" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
