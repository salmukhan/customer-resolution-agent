"""Write evals/baseline.json from a reference run: python -m evals.make_baseline runs/<ts>"""

import json
import sys
from collections import defaultdict
from itertools import chain, zip_longest
from pathlib import Path

from evals.tasks import load_tasks
from retail.tools import WRITE_TOOLS

CI_SIZE = 10
MAX_FAILED_RUNS = 7
OUT = Path(__file__).resolve().parent / "baseline.json"


def first_write(task: dict) -> str:
    names = [a["name"] for a in task["evaluation_criteria"]["actions"] if a["name"] in WRITE_TOOLS]
    return names[0] if names else "read_only"


def pick_ci_set(stable_ids: list[str], tasks: dict) -> list[str]:
    groups = defaultdict(list)
    for task_id in stable_ids:
        groups[first_write(tasks[task_id])].append(task_id)
    round_robin = chain.from_iterable(zip_longest(*groups.values()))
    return [t for t in round_robin if t is not None][:CI_SIZE]


def main(run_dir: Path) -> None:
    summary = json.loads((run_dir / "summary.json").read_text())
    tasks = {str(t["id"]): t for t in load_tasks("train")}
    baseline = {
        "run": run_dir.name,
        "agent_model": summary["agent_model"],
        "simulator_model": summary["simulator_model"],
        "k": summary["k"],
        "pass_hat": summary["pass_hat"],
        "cost_per_conversation_usd": round(
            summary["cost_per_conversation_usd"] + summary["sim_cost_per_conversation_usd"], 4
        ),
        "ci_task_ids": pick_ci_set(summary["stable_pass"], tasks),
        "max_failed_runs": MAX_FAILED_RUNS,
    }
    OUT.write_text(json.dumps(baseline, indent=2) + "\n")
    print(json.dumps(baseline, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
