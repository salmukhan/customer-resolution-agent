# scripts/run_one_task.py
"""Run one train task (agent vs customer simulator) and print the full transcript."""
import json
import sys

from openai import OpenAI

from agent.tool_schemas import REASON_FIELD
from evals.run_tasks import run_task
from evals.tasks import load_tasks
from retail.db import load_db


def print_transcript(messages: list[dict]) -> None:
    for m in messages:
        if m["role"] == "user":
            print(f"\nCUSTOMER: {m['content']}")
        elif m["role"] == "assistant":
            if m.get("content"):
                print(f"\nAGENT: {m['content']}")
            for call in m.get("tool_calls", []):
                args = json.loads(call["function"]["arguments"])
                reason = args.pop(REASON_FIELD, "")
                print(f"  TOOL {call['function']['name']}({args})")
                print(f"       why: {reason}")
        elif m["role"] == "tool":
            print(f"       -> {m['content'][:200]}")


def main() -> None:
    task_id = sys.argv[1] if len(sys.argv) > 1 else "0"
    task = next((t for t in load_tasks("train") if t["id"] == task_id), None)
    if task is None:
        sys.exit(f"Task {task_id} is not in the train split")
    success, latencies, usage, messages = run_task(OpenAI(), load_db(), task)
    print_transcript(messages)
    print(
        f"\nSUCCESS {success} | agent turns {len(latencies)} | usage {usage}")


if __name__ == "__main__":
    main()
