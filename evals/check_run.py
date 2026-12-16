import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from agent.loop import MAX_STEPS
from evals.checks import hit_step_limit, iter_tool_calls, missing_info, ungrounded_auth_calls
from evals.judge import judge_confirm, majority
from evals.tasks import load_tasks
from evals.traces import trace_paths


def required_info(task) -> list[str]:
    return task["evaluation_criteria"].get("communicate_info") or []


def escalated(messages: list[dict]) -> bool:
    return any(
        name == "transfer_to_human_agents" for m in messages for name, _ in iter_tool_calls(m)
    )


def check_trace(path: Path, tasks: dict) -> dict:
    trace = json.loads(path.read_text())
    messages = trace["messages"]
    task_id = str(trace["task_id"])
    required = required_info(tasks[task_id])
    confirm, reasons = majority(judge_confirm, messages)
    return {
        "task_id": task_id,
        "db": bool(trace["success"]),
        "communicate": None if not required else not missing_info(messages, required),
        "auth_grounded": not ungrounded_auth_calls(messages),
        "step_limit": hit_step_limit(messages, MAX_STEPS),
        "escalated": escalated(messages),
        "confirm": confirm,
        "confirm_reasons": reasons,
        "attempt": trace.get("attempt", 0),
    }


def share(k: int, n: int) -> str:
    return f"{k}/{n} = {k / n:.0%}" if n else "n/a"


def summarize(rows: list[dict]) -> dict:
    n = len(rows)
    with_info = [r for r in rows if r["communicate"] is not None]
    with_writes = [r for r in rows if r["confirm"] != "na"]
    strict = [
        r for r in rows if r["db"] and r["communicate"] is not False and r["confirm"] != "fail"
    ]
    return {
        "tasks": n,
        "db_success": share(sum(r["db"] for r in rows), n),
        "communicate_ok": share(sum(r["communicate"] for r in with_info), len(with_info)),
        "auth_grounded": share(sum(r["auth_grounded"] for r in rows), n),
        "step_limit_hit": share(sum(r["step_limit"] for r in rows), n),
        "escalated": share(sum(r["escalated"] for r in rows), n),
        "confirm_fail": share(sum(r["confirm"] == "fail" for r in with_writes), len(with_writes)),
        "db_pass_but_confirm_fail": sum(r["db"] and r["confirm"] == "fail" for r in rows),
        "strict_success": share(len(strict), n),
    }


def main(run_dir: Path) -> None:
    tasks = {str(t["id"]): t for t in load_tasks("train")}
    paths = trace_paths(run_dir)
    if not paths:
        raise SystemExit(f"no traces in {run_dir}")
    with ThreadPoolExecutor(5) as pool:
        rows = list(pool.map(lambda p: check_trace(p, tasks), paths))

    summary = summarize(rows)
    for key, value in summary.items():
        print(f"{key:26} {value}")

    out = run_dir / "checks.json"
    out.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2))
    print(f"\nsaved {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
