def compare(baseline: dict, summary: dict) -> list[str]:
    problems = []
    for key in ("agent_model", "simulator_model"):
        if summary[key] != baseline[key]:
            problems.append(
                f"{key} {summary[key]} != baseline {baseline[key]} -> re-record baseline"
            )
    failed = 0
    for task_id in baseline["ci_task_ids"]:
        runs = summary["trials"].get(task_id, [])
        if not runs:
            problems.append(f"task {task_id}: missing")
            continue
        if not any(runs):
            problems.append(f"task {task_id}: failed all {len(runs)} runs")
        failed += runs.count(False)
    if failed > baseline["max_failed_runs"]:
        problems.append(f"{failed} failed runs > {baseline['max_failed_runs']}")
    return problems
