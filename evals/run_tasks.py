import argparse
import statistics
import sys
import time
import uuid
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from langfuse import get_client, propagate_attributes

from agent.approval import AutoApprove
from agent.gate import Session
from agent.loop import agent_turn
from config import AGENT_MODEL, EST_TASK_USD, EVAL_BUDGET_USD, SIMULATOR_MODEL, cost_usd
from evals.budget import Budget, BudgetExceeded
from evals.passk import flaky, pass_hat_k, stable_pass
from evals.simulator import CustomerSimulator, is_done
from evals.tasks import load_tasks
from evals.traces import new_run_dir, save_summary, save_trace
from openai_client import openai_client
from retail.db import db_hash, load_db
from retail.tools import TOOLS

N_TASKS = 20
MAX_TURNS = 15
WORKERS = 5
VERBOSE = False
GREETING = "Hi! How can I help you today?"


def diff_dbs(agent_db, gold):
    for oid, order in agent_db.orders.items():
        if order != gold.orders[oid]:
            print(f"  ORDER {oid}")
            print(f"    agent: {order.model_dump(exclude={'items', 'address', 'fulfillments'})}")
            print(
                f"    gold:  {gold.orders[oid].model_dump(exclude={'items', 'address', 'fulfillments'})}"
            )
    for uid, user in agent_db.users.items():
        if user != gold.users[uid]:
            print(f"  USER {uid} differs")


def gold_db(base, task):
    db = base.model_copy(deep=True)
    for action in task["evaluation_criteria"]["actions"]:
        try:
            TOOLS[action["name"]](db, **action["arguments"])
        except Exception:
            pass
    return db


def run_task(client, base, task):
    db = base.model_copy(deep=True)
    session = Session()
    sim = CustomerSimulator(client, task["user_scenario"]["instructions"])
    messages = [{"role": "assistant", "content": GREETING}]
    usage = {"input": 0, "output": 0, "cached": 0, "cache_write": 0}
    latencies = []
    agent_msg = GREETING
    with propagate_attributes(
        session_id=f"eval-task-{task['id']}-{uuid.uuid4().hex[:8]}",
        environment="eval",
        metadata={"task_id": str(task["id"])},
    ):
        for _ in range(MAX_TURNS):
            customer = sim.respond(agent_msg)
            if VERBOSE:
                print(f"CUSTOMER: {customer}")
            if is_done(customer):
                break
            messages.append({"role": "user", "content": customer})
            t0 = time.perf_counter()
            agent_msg = agent_turn(client, messages, db, usage, session, AutoApprove())
            latencies.append(time.perf_counter() - t0)
            if VERBOSE:
                print(f"  AGENT: {agent_msg}")
            if session.handoff is not None:
                break
    gold = gold_db(base, task)
    success = db_hash(db) == db_hash(gold)
    if not success and VERBOSE:
        diff_dbs(db, gold)
    return success, latencies, usage, messages, sim.usd


def run_and_report(client, base, budget, job):
    """Run one attempt in a worker thread; never let one failure kill the whole run."""
    task, attempt = job
    if not budget.try_reserve():
        return None
    actual = EST_TASK_USD
    try:
        result = run_task(client, base, task)
        usage, sim_usd = result[2], result[4]
        actual = (
            cost_usd(
                AGENT_MODEL,
                usage["input"],
                usage["output"],
                usage.get("cached", 0),
                usage.get("cache_write", 0),
            )
            + sim_usd
        )
    except Exception as e:
        print(f"{task['id']}#{attempt}: ERROR {e}", flush=True)
        return (
            False,
            [],
            {"input": 0, "output": 0, "cached": 0, "cache_write": 0},
            [{"role": "error", "content": str(e)}],
            0.0,
        )
    finally:
        budget.settle(actual)
    print(f"{task['id']}#{attempt}: {'✅' if result[0] else '❌'}", flush=True)
    return result


def task_metrics(
    n_tasks: int = N_TASKS,
    k: int = 1,
    budget_usd: float = EVAL_BUDGET_USD,
    *,
    task_ids: list[str] | None = None,
    split: str = "train",
) -> dict:
    client = openai_client()
    base = load_db()
    tasks = load_tasks(split)
    tasks = [t for t in tasks if str(t["id"]) in task_ids] if task_ids else tasks[:n_tasks]
    jobs = [(task, attempt) for attempt in range(k) for task in tasks]
    if not jobs:
        raise ValueError("No tasks selected")
    budget = Budget(budget_usd, EST_TASK_USD)
    budget.preflight(len(jobs))
    run_dir = new_run_dir()

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(partial(run_and_report, client, base, budget), jobs))

    trials = defaultdict(list)
    all_latencies, agent_costs, sim_costs = [], [], []
    for (task, attempt), result in zip(jobs, results, strict=True):
        if result is None:
            continue
        success, latencies, usage, messages, sim_usd = result
        save_trace(run_dir, task["id"], success, usage, latencies, messages, attempt=attempt)
        trials[task["id"]].append(success)
        all_latencies.extend(latencies)
        agent_costs.append(
            cost_usd(
                AGENT_MODEL,
                usage["input"],
                usage["output"],
                usage.get("cached", 0),
                usage.get("cache_write", 0),
            )
        )
        sim_costs.append(sim_usd)

    outcomes = [ok for runs in trials.values() for ok in runs]
    summary = {
        "split": split,
        "agent_model": AGENT_MODEL,
        "simulator_model": SIMULATOR_MODEL,
        "task_success": sum(outcomes) / len(outcomes),
        "p50_latency_s": round(statistics.median(all_latencies), 2) if all_latencies else None,
        "cost_per_conversation_usd": round(sum(agent_costs) / len(agent_costs), 4),
        "sim_cost_per_conversation_usd": round(sum(sim_costs) / len(sim_costs), 4),
        "total_cost_usd": round(budget.spent, 4),
        "k": k,
        "pass_hat": None
        if budget.stopped
        else {i: round(pass_hat_k(trials, i), 3) for i in range(1, k + 1)},
        "flaky": flaky(trials),
        "stable_pass": stable_pass(trials),
        "budget_exceeded": budget.stopped,
        "trials": dict(trials),
    }
    failed_ids = [task_id for task_id, runs in trials.items() if not all(runs)]
    save_summary(
        run_dir,
        {
            "agent_model": AGENT_MODEL,
            "simulator_model": SIMULATOR_MODEL,
            "n_tasks": len(tasks),
            **summary,
            "failed_ids": failed_ids,
        },
    )
    print(f"traces: {run_dir}")
    get_client().flush()
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("n", type=int, nargs="?", default=N_TASKS)
    parser.add_argument("--k", type=int, default=1)
    parser.add_argument("--budget", type=float, default=EVAL_BUDGET_USD)
    parser.add_argument("--split", choices=["train", "test"], default="train")
    args = parser.parse_args()
    try:
        summary = task_metrics(args.n, args.k, args.budget, split=args.split)
    except BudgetExceeded as e:
        print(e)
        sys.exit(2)
    print(summary)
    if summary["budget_exceeded"]:
        sys.exit(2)
