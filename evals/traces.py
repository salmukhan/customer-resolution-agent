import json
from datetime import datetime
from pathlib import Path

from agent.tool_schemas import REASON_FIELD

RUNS_DIR = Path(__file__).resolve().parents[1] / "runs"


def new_run_dir() -> Path:
    """Create runs/<timestamp>/ for one eval run."""
    path = RUNS_DIR / datetime.now().strftime("%Y%m%d-%H%M%S")
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_trace(
    run_dir: Path,
    task_id: str,
    success: bool,
    usage: dict,
    latencies: list[float],
    messages: list[dict],
    attempt: int = 0,
) -> None:
    """One readable JSON file per task: result + full transcript."""
    data = {
        "task_id": task_id,
        "success": success,
        "usage": usage,
        "latencies": latencies,
        "messages": messages,
        "attempt": attempt,
    }
    (run_dir / f"{task_id}-{attempt}.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False)
    )


def save_summary(run_dir: Path, summary: dict) -> None:
    """Metrics and config of the whole run, to compare runs later."""
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))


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


def trace_paths(run_dir: Path) -> list[Path]:
    return sorted(p for p in run_dir.glob("*.json") if p.stem.split("-")[0].isdigit())


def find_trace(run_dir: Path, task_id: str, attempt: int = 0) -> Path:
    names = [f"{task_id}-{attempt}.json"] + ([f"{task_id}.json"] if attempt == 0 else [])
    for name in names:
        path = run_dir / name
        if path.exists():
            return path
    raise FileNotFoundError(f"no trace for task {task_id} attempt {attempt} in {run_dir}")
