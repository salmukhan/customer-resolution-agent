import json
import sys
from pathlib import Path

from retail.tools import WRITE_TOOLS

NOT_RUN = ("Not done yet", "Error", "Access denied")
rows = []
for path in sorted(Path(sys.argv[1]).glob("*-*.json")):
    trace = json.loads(path.read_text())
    msgs = trace["messages"]
    results = {m["tool_call_id"]: m["content"] or "" for m in msgs if m["role"] == "tool"}
    calls = [
        (c["function"]["name"], results.get(c["id"], ""))
        for m in msgs
        if m["role"] == "assistant"
        for c in m.get("tool_calls") or []
    ]
    writes = [r for n, r in calls if n in WRITE_TOOLS]
    rows.append(
        {
            "run": path.stem,
            "ok": trace["success"],
            "proposed": sum(r.startswith("Not done yet") for r in writes),
            "executed": sum(not r.startswith(NOT_RUN) for r in writes),
            "auth_denied": sum("Use only values" in r for n, r in calls),
            "logged_in": any(
                n.startswith("find_user_id") and not r.startswith(NOT_RUN) for n, r in calls
            ),
        }
    )
failed = [r for r in rows if not r["ok"]]
print(f"failed runs: {len(failed)} of {len(rows)}")
print(
    "proposed, never executed:", [r["run"] for r in failed if r["proposed"] and not r["executed"]]
)
print("proposed again and again:", [r["run"] for r in failed if r["proposed"] > r["executed"] + 1])
print("never logged in:", [r["run"] for r in failed if not r["logged_in"]])
print(
    "auth denials, all runs:",
    sum(r["auth_denied"] for r in rows),
    "| failed runs with a denial:",
    [r["run"] for r in failed if r["auth_denied"]],
)
