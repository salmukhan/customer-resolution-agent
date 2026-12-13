import json

from langfuse.openai import OpenAI

STOP = "###STOP###"

SYSTEM = """You are a customer talking to an online store's support agent. Play this role:

{instructions}

Rules:
- You are the CUSTOMER, not the support agent. Never ask the agent for personal details, never offer help, never confirm actions on the agent's behalf.
- Write one short, natural message at a time, like a real customer in a chat.
- Reveal information only when the agent asks for it. Never invent details that are not in your instructions.
- If the agent asks for something you don't know, say you don't know.
- When your request is fully handled, or the agent cannot help, reply with exactly: {stop}
- Only use facts from your instructions. If the agent asks for something that is not there
  (an order id, a product name, an email), say you don't know or don't remember. Never invent it."""


class CustomerSimulator:
    def __init__(self, client: OpenAI, instructions: dict, model: str = "gpt-4.1-mini"):
        self.client = client
        self.model = model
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
            model=self.model,
            messages=self.messages,
            name="simulate-customer-reply",
        )
        content = response.choices[0].message.content
        self.messages.append({"role": "assistant", "content": content})
        return content


def is_done(message: str) -> bool:
    return STOP in message
