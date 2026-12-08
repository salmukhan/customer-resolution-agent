import statistics
import time

from openai import OpenAI

from agent.loop import agent_turn
from evals.simulator import CustomerSimulator, is_done
from evals.tasks import load_tasks
from retail.db import db_hash, load_db
from retail.tools import TOOLS

N_TASKS = 20
MAX_TURNS = 15
VERBOSE = False
PRICE_IN, PRICE_OUT = 0.4, 1.5
SYSTEM = "You are a customer support agent for an online store. Help the customer using the available tools."
GREETING = "Hi! How can I help you today?"

def diff_dbs(agent_db, gold):
    """Печатает заказы и клиентов, которые отличаются от правильного ответа."""
    for oid, order in agent_db.orders.items():
        if order != gold.orders[oid]:
            print(f"  ORDER {oid}")
            print(f"    agent: {order.model_dump(exclude={'items', 'address', 'fulfillments'})}")
            print(f"    gold:  {gold.orders[oid].model_dump(exclude={'items', 'address', 'fulfillments'})}")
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
    sim = CustomerSimulator(client, task["user_scenario"]["instructions"])
    messages = [{"role": "system", "content": SYSTEM}, {"role": "assistant", "content": GREETING}]
    usage = {"input": 0, "output": 0}
    latencies = []
    agent_msg = GREETING
    for _ in range(MAX_TURNS):
        customer = sim.respond(agent_msg)
        if VERBOSE:
            print(f"CUSTOMER: {customer}")
        if is_done(customer):
            break
        messages.append({"role": "user", "content": customer})
        t0 = time.perf_counter()
        agent_msg = agent_turn(client, messages, db, usage)
        latencies.append(time.perf_counter() - t0)
        if VERBOSE:
            print(f"  AGENT: {agent_msg}")
    gold = gold_db(base, task)
    success = db_hash(db) == db_hash(gold)
    if not success and VERBOSE:
        diff_dbs(db, gold)
    return success, latencies, usage

def task_metrics(n_tasks: int = 20) -> dict:
    client = OpenAI()
    base = load_db()
    successes, all_latencies, costs = [], [], []
    for task in load_tasks("train")[:N_TASKS]:
        success, latencies, usage = run_task(client, base, task)
        print(f"{task['id']} {'✅' if success else '❌'}")
        successes.append(success)
        all_latencies.extend(latencies)
        costs.append(usage["input"] * PRICE_IN / 1e6 + usage["output"] * PRICE_OUT / 1e6)
    return {
        "task_success": sum(successes) / len(successes),
        "p50_latency_s": f"{statistics.median(all_latencies)}",
        "cost_per_conversation_usd": f"{sum(costs) / len(costs)}"
    }

if __name__ == "__main__":
    print(task_metrics(N_TASKS))