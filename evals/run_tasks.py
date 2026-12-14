import statistics
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from langfuse import get_client, propagate_attributes

from agent.approval import AutoApprove
from agent.gate import Session
from agent.loop import agent_turn
from config import AGENT_MODEL, SIMULATOR_MODEL, cost_usd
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
    usage = {"input": 0, "output": 0}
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
    return success, latencies, usage, messages


def run_and_report(client, base, task):
    """Run one task in a worker thread; never let one failure kill the whole run."""
    try:
        result = run_task(client, base, task)
    except Exception as e:
        print(f"{task['id']}: ERROR {e}", flush=True)
        return False, [], {"input": 0, "output": 0}, [{"role": "error", "content": str(e)}]
    print(f"{task['id']}: {'✅' if result[0] else '❌'}", flush=True)
    return result


def task_metrics(n_tasks: int = N_TASKS) -> dict:
    """Run n train tasks in parallel, save one trace per task, return aggregate metrics."""
    client = openai_client()
    base = load_db()
    tasks = load_tasks("train")[:n_tasks]
    run_dir = new_run_dir()

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(partial(run_and_report, client, base), tasks))

    successes, all_latencies, costs = [], [], []
    for task, (success, latencies, usage, messages) in zip(tasks, results, strict=True):
        save_trace(run_dir, task["id"], success, usage, latencies, messages)
        successes.append(success)
        all_latencies.extend(latencies)
        costs.append(cost_usd(AGENT_MODEL, usage["input"], usage["output"]))

    summary = {
        "task_success": sum(successes) / len(successes),
        "p50_latency_s": round(statistics.median(all_latencies), 2) if all_latencies else None,
        "cost_per_conversation_usd": round(sum(costs) / len(costs), 4),
    }
    failed_ids = [t["id"] for t, ok in zip(tasks, successes) if not ok]
    save_summary(
        run_dir,
        {
            "agent_model": AGENT_MODEL,
            "simulator_model": SIMULATOR_MODEL,
            "n_tasks": n_tasks,
            **summary,
            "failed_ids": failed_ids,
        },
    )
    print(f"traces: {run_dir}")
    get_client().flush()
    return summary


if __name__ == "__main__":
    print(task_metrics(int(sys.argv[1]) if len(sys.argv) > 1 else N_TASKS))
