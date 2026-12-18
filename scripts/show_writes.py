import json
import sys
from pathlib import Path

from retail.tools import WRITE_TOOLS

run_dir = Path(sys.argv[1])
for name in sys.argv[2:]:
    msgs = json.loads((run_dir / f"{name}.json").read_text())["messages"]
    results = {m["tool_call_id"]: (m["content"] or "")[:25] for m in msgs if m["role"] == "tool"}
    turn, last = 0, {}
    print(f"\n== {name}")
    for m in msgs:
        if m["role"] == "user":
            turn += 1
        for c in m.get("tool_calls") or []:
            tool = c["function"]["name"]
            if tool not in WRITE_TOOLS:
                continue
            args = json.loads(c["function"]["arguments"])
            args.pop("call_reason", None)
            prev = last.get(tool)
            diff = (
                {k: (prev.get(k), v) for k, v in args.items() if prev.get(k) != v}
                if prev
                else "first"
            )
            print(f"turn {turn} {tool} -> {results.get(c['id'], '')!r} diff={diff}")
            last[tool] = args
