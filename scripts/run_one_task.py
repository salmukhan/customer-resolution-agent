"""Run one train task (agent vs customer simulator) and print the full transcript."""
import sys

from langfuse import get_client
from openai_client import openai_client

from evals.run_tasks import run_task
from evals.tasks import load_tasks
from retail.db import load_db
from evals.traces import print_transcript


def main() -> None:
    task_id = sys.argv[1] if len(sys.argv) > 1 else "0"
    task = next((t for t in load_tasks("train") if t["id"] == task_id), None)
    if task is None:
        sys.exit(f"Task {task_id} is not in the train split")
    success, latencies, usage, messages = run_task(openai_client(), load_db(), task)
    print_transcript(messages)
    print(
        f"\nSUCCESS {success} | agent turns {len(latencies)} | usage {usage}")
    get_client().flush()


if __name__ == "__main__":
    main()
