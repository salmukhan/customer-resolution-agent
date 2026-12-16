import json
import sys
from pathlib import Path

from evals.tasks import load_tasks
from evals.traces import find_trace

run_dir, task_id = Path(sys.argv[1]), sys.argv[2]
attempt = int(sys.argv[3]) if len(sys.argv) > 3 else 0
trace = json.loads(find_trace(run_dir, task_id, attempt).read_text())
task = {str(t["id"]): t for t in load_tasks("train")}[task_id]

print("DB PASS:", trace["success"])
print("SCENARIO:", task["user_scenario"]["instructions"]["reason_for_call"])
print("\nGOLD:")
for a in task["evaluation_criteria"]["actions"]:
    print(" ", a["name"], a["arguments"])
print("\nCONVERSATION:")
for m in trace["messages"]:
    if m["role"] == "tool":
        print("    ->", m["content"][:150])
    elif m.get("tool_calls"):
        for c in m["tool_calls"]:
            print("  TOOL", c["function"]["name"], c["function"]["arguments"][:200])
    else:
        who = "AGENT" if m["role"] == "assistant" else "CUSTOMER"
        print(f"\n{who}: {m['content']}")
