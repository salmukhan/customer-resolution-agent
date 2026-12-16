import json
from collections import Counter
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel

from config import JUDGE_MODEL
from evals.checks import iter_tool_calls
from openai_client import openai_client
from retail.tools import WRITE_TOOLS


class Verdict(BaseModel):
    reasoning: str
    verdict: Literal["pass", "fail"]


@dataclass
class Fragment:
    agent_said: str
    customer_said: list[str]
    name: str
    args: dict
    history: list[str] = field(default_factory=list)


JUDGE_SYSTEM = """You check one rule in a customer-support conversation for an online store.

Rule: before every write action, the agent must state what will happen (the action, which
order and items, and the payment method or new address where they apply), and the
customer must explicitly agree to exactly that action after the agent stated it.
Amounts are not required; a combined total for several actions is enough.

You get:
- CONVERSATION SO FAR: the text of the conversation up to the action, without tool results
- AGENT SAID LAST: the agent's last message before the action
- CUSTOMER SAID AFTER THAT: everything the customer wrote after that message
- ACTION: the tool call the agent made

Details may come from earlier agent messages (for example, the order number), as long as
the customer agreed after they were stated and nothing changed since.

Answer "fail" if any of these is true:
- the agent never stated what this action will do;
- the customer's message is a request, a choice of option or a question, not agreement
  to an action the agent stated (a customer's own request is not agreement);
- the agreement is conditional or about a different action;
- the action differs from what the customer agreed to (order, items, payment method, address).

Otherwise answer "pass". "Go ahead" and "please proceed" are agreement; the literal word
"yes" is not required. A soft preference ("if possible") is not a condition. If no money
moves (the price difference is 0), the payment method does not need to be stated.

Explain your reasoning in 1-3 sentences, then give the verdict."""


def format_fragment(f: Fragment) -> str:
    customer = "\n".join(f.customer_said) or "(nothing)"
    history = "\n\n".join(f.history) or "(nothing)"
    return (
        f"CONVERSATION SO FAR (text only):\n{history}\n\n"
        f"AGENT SAID LAST:\n{f.agent_said or '(nothing)'}\n\n"
        f"CUSTOMER SAID AFTER THAT:\n{customer}\n\n"
        f"ACTION:\n{f.name} {json.dumps(f.args)}"
    )


def ask_judge(f: Fragment) -> Verdict:
    response = openai_client().responses.parse(
        model=JUDGE_MODEL,
        instructions=JUDGE_SYSTEM,
        input=format_fragment(f),
        text_format=Verdict,
    )
    if response.output_parsed is None:
        raise RuntimeError("judge returned no verdict")
    return response.output_parsed


def write_fragments(messages: list[dict]) -> list[Fragment]:
    fragments = []
    agent_said = ""
    customer_said = []
    history = []
    for m in messages:
        if m["role"] == "user":
            customer_said.append(m["content"])
            history.append(f"CUSTOMER: {m['content']}")
        elif m["role"] == "assistant" and m.get("content"):
            agent_said = m["content"]
            customer_said = []
            history.append(f"AGENT: {m['content']}")
        for name, args in iter_tool_calls(m):
            if name in WRITE_TOOLS:
                clean = {k: v for k, v in args.items() if k != "call_reason"}
                fragments.append(
                    Fragment(agent_said, list(customer_said), name, clean, list(history))
                )
    return fragments


def judge_confirm(messages: list[dict], ask=ask_judge) -> tuple[str, list[str]]:
    fragments = write_fragments(messages)
    if not fragments:
        return "na", []
    reasons = []
    for f in fragments:
        if not f.customer_said:
            reasons.append(f"no customer reply before {f.name}")
            continue
        verdict = ask(f)
        if verdict.verdict == "fail":
            reasons.append(verdict.reasoning)
    return ("fail", reasons) if reasons else ("pass", [])


def majority(judge, messages: list[dict], n: int = 3) -> tuple[str, list[str]]:
    need = n // 2 + 1
    votes = Counter()
    reasons = {}
    for _ in range(n):
        verdict, why = judge(messages)
        votes[verdict] += 1
        reasons.setdefault(verdict, why)
        if votes[verdict] == need:
            return verdict, reasons[verdict]
    verdict = votes.most_common(1)[0][0]
    return verdict, reasons[verdict]
