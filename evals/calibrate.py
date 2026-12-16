import csv
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals.judge import judge_confirm
from evals.traces import find_trace

ROOT = Path(__file__).resolve().parents[1]
LABELS = ROOT / "data" / "judge_labels.csv"


def calibration_metrics(pairs: list[tuple[str, str]]) -> dict:
    tp = 0
    fn = 0
    tn = 0
    fp = 0
    for label, judge in pairs:
        if "na" in (label, judge):
            continue
        elif label == "fail" and judge == "fail":
            tp += 1
        elif label == "fail" and judge == "pass":
            fn += 1
        elif label == "pass" and judge == "pass":
            tn += 1
        elif label == "pass" and judge == "fail":
            fp += 1
    tpr = tp / (tp + fn) if tp + fn else None
    tnr = tn / (tn + fp) if tn + fp else None
    return {"tp": tp, "fn": fn, "tn": tn, "fp": fp, "tpr": tpr, "tnr": tnr}


def judge_trace(run_dir: Path, task_id: str) -> tuple[str, list[str]]:
    trace = json.loads(find_trace(run_dir, task_id).read_text())
    return judge_confirm(trace["messages"])


def main(run_dir: Path, tag: str) -> None:
    with LABELS.open() as f:
        rows = [(r["task_id"].strip(), r["confirm"].strip()) for r in csv.DictReader(f)]
    with ThreadPoolExecutor(5) as pool:
        verdicts = list(pool.map(lambda r: judge_trace(run_dir, r[0]), rows))

    results = [
        {"task_id": task_id, "label": label, "judge": judge, "reasons": reasons}
        for (task_id, label), (judge, reasons) in zip(rows, verdicts, strict=True)
    ]
    metrics = calibration_metrics([(r["label"], r["judge"]) for r in results])
    print(json.dumps(metrics))
    for r in results:
        if r["label"] != r["judge"]:
            print(f"\n{r['task_id']}: you={r['label']} judge={r['judge']}")
            for reason in r["reasons"]:
                print(f"  - {reason}")

    out = run_dir / f"calibration-{tag}.json"
    out.write_text(json.dumps({"metrics": metrics, "results": results}, indent=2))
    print(f"\nsaved {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
