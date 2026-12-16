import json

from langfuse.openai import OpenAI

from config import SIMULATOR_MODEL, chat_kwargs, cost_usd

STOP = "###STOP###"

SYSTEM = """You are a customer talking to an online store's support agent. Play this role:

{instructions}

Rules:
- You are the CUSTOMER, not the support agent. Never ask the agent for personal details, never offer help, never confirm actions on the agent's behalf.
- Write one short, natural message at a time, like a real customer in a chat.
- Facts in your instructions are yours: share them when the agent asks, not before. Your name is part of your user id (e.g. jane_doe_1234 → Jane Doe).
- If the agent asks for a fact that is not in your instructions (an order id, an email, a payment method), say you don't know. Never invent it.
- When the agent proposes details it found itself (an order, items, a payment method) and they match your request, confirm them. Not remembering them yourself is no reason to refuse.
- Follow the preferences in your instructions literally. Decline an option only if it contradicts them (a different item, color, size, material or payment method than you asked for).
- If an option matches every preference you stated but has details your instructions do not mention (a compartment, a brightness level), accept it. If the agent asks you to pick such a detail, keep what your current item has; if that is not possible, take the agent's suggestion.
- If the agent needs a choice your instructions do not cover to proceed (e.g. where to send a refund), choose the order's original payment method.
- When your request is fully handled, or the agent cannot help, reply with exactly: {stop}"""


class CustomerSimulator:
    def __init__(self, client: OpenAI, instructions: dict, model: str = SIMULATOR_MODEL):
        self.client = client
        self.model = model
        self.usd = 0.0
        self.messages = [
            {
                "role": "system",
                "content": SYSTEM.format(
                    instructions=json.dumps(instructions, indent=2), stop=STOP
                ),
            }
        ]

    def respond(self, agent_message: str) -> str:
        self.messages.append({"role": "user", "content": agent_message})
        response = self.client.chat.completions.create(
            **chat_kwargs(self.model),
            messages=self.messages,
            name="simulate-customer-reply",
        )
        self.usd += cost_usd(
            self.model, response.usage.prompt_tokens, response.usage.completion_tokens
        )
        content = response.choices[0].message.content
        self.messages.append({"role": "assistant", "content": content})
        return content


def is_done(message: str) -> bool:
    return STOP in message
