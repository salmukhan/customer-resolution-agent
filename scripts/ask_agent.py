"""Ask the agent one question and print every tool call it makes."""

import sys

from langfuse import get_client

from agent.approval import ConsoleApprover
from agent.gate import Session
from agent.loop import agent_turn
from openai_client import openai_client
from retail.db import load_db


def main() -> None:
    messages = [{"role": "user", "content": sys.argv[1]}]
    usage = {"input": 0, "output": 0, "cached": 0, "cache_write": 0}
    reply = agent_turn(openai_client(), messages, load_db(), usage, Session(), ConsoleApprover())

    for m in messages:
        for call in m.get("tool_calls", []):
            print(f"TOOL  {call['function']['name']}({call['function']['arguments']})")
    print(f"\nREPLY {reply}")
    print(f"USAGE {usage}")
    get_client().flush()


if __name__ == "__main__":
    main()
