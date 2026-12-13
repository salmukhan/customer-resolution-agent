from openai_client import openai_client

from evals.simulator import CustomerSimulator, is_done
from evals.tasks import load_tasks

task = load_tasks("train")[0]
sim = CustomerSimulator(openai_client(), task["user_scenario"]["instructions"])

print(f"---Task---\n{task}")
print(f"---Instructions---\n{task["user_scenario"]["instructions"]}")

agent_msg = "Hi! How can I help you today?"
while True:
    customer = sim.respond(agent_msg)
    print(f"CUSTOMER: {customer}")
    if is_done(customer):
        break
    agent_msg = input("YOU (agent): ")
