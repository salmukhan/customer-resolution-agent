import json
import statistics
import sys
from collections import Counter
from pathlib import Path

from config import cost_usd
from evals.make_baseline import first_write
from evals.tasks import load_tasks


def pct(values: list[float], p: int) -> float:
    return statistics.quantiles(values, n=100, method="inclusive")[p - 1]


def load_conversations(run_dir: Path, model: str) -> list[dict]:
    tasks = {t["id"]: t for t in load_tasks("train")}
    convs = []
    for path in sorted(run_dir.glob("*-*.json")):
        trace = json.loads(path.read_text())
        usage = trace["usage"]
        cached = usage.get("cached", 0)
        write = usage.get("cache_write", 0)
        convs.append(
            {
                "success": trace["success"],
                "agent_usd": cost_usd(model, usage["input"], usage["output"], cached, write),
                "input_tokens": usage["input"],
                "cached_tokens": cached,
                "llm_calls": sum(m["role"] == "assistant" for m in trace["messages"]),
                "turn_seconds": trace["latencies"],
                "first_write_tool": first_write(tasks[trace["task_id"]]),
                "write_tokens": write,
            }
        )
    return convs


def report(run_dir: Path) -> str:
    summary = json.loads((run_dir / "summary.json").read_text())
    convs = load_conversations(run_dir, summary["agent_model"])
    n = len(convs)
    resolved = sum(c["success"] for c in convs)
    agent_usd = sum(c["agent_usd"] for c in convs)
    input_tokens = sum(c["input_tokens"] for c in convs)
    cached = sum(c["cached_tokens"] for c in convs)
    llm_calls = sum(c["llm_calls"] for c in convs)
    turns = [t for c in convs for t in c["turn_seconds"]]
    total = Counter(c["first_write_tool"] for c in convs)
    failed = Counter(c["first_write_tool"] for c in convs if not c["success"])
    writes = sum(c["write_tokens"] for c in convs)
    ph = summary["pass_hat"]
    p3 = f"{ph['3']:.3f}" if "3" in ph else "n/a"

    rows = [
        ("pass^1 / pass^3", f"{ph['1']:.3f} / {p3}"),
        ("agent $ / conversation", f"{agent_usd / n:.4f}"),
        ("agent $ / resolved", f"{agent_usd / resolved:.4f}"),
        ("input tokens / conversation", f"{input_tokens / n:,.0f}"),
        ("cached share of input", f"{cached / input_tokens:.0%}"),
        ("LLM calls / conversation", f"{llm_calls / n:.1f}"),
        (f"turn p50 / p95, s (n={len(turns)})", f"{pct(turns, 50):.2f} / {pct(turns, 95):.2f}"),
        ("cache writes / conversation", f"{writes / n:,.0f}"),
    ]
    lines = ["| metric | value |", "|---|---|", *(f"| {k} | {v} |" for k, v in rows)]
    lines += ["", "| first write tool | failed / total |", "|---|---|"]
    lines += [f"| {tool} | {failed[tool]} / {total[tool]} |" for tool, _ in total.most_common()]
    return "\n".join(lines)


if __name__ == "__main__":
    print(report(Path(sys.argv[1])))
