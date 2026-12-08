import json

from openai import OpenAI

from agent.tool_schemas import tool_schema
from retail.models import RetailDB
from retail.tools import TOOLS

MODEL = "gpt-4.1-mini"
MAX_STEPS = 10
TOOL_SCHEMAS = [tool_schema(f) for f in TOOLS.values()]


def to_text(result) -> str:
    return result.model_dump_json() if hasattr(result, "model_dump_json") else str(result)


def agent_turn(client: OpenAI, messages: list[dict], db: RetailDB, usage: dict) -> str:
    """Call tools until the model replies with text. Appends every message to `messages`."""
    for _ in range(MAX_STEPS):
        resp = client.chat.completions.create(model=MODEL, messages=messages, tools=TOOL_SCHEMAS)
        usage["input"] += resp.usage.prompt_tokens
        usage["output"] += resp.usage.completion_tokens
        msg = resp.choices[0].message

        if not msg.tool_calls:
            messages.append({"role": "assistant", "content": msg.content})
            return msg.content

        messages.append({
            "role": "assistant",
            "content": msg.content,
            "tool_calls": [
                {"id": c.id, "type": "function",
                 "function": {"name": c.function.name, "arguments": c.function.arguments}}
                for c in msg.tool_calls
            ],
        })
        for call in msg.tool_calls:
            try:
                args = json.loads(call.function.arguments)
                result = to_text(TOOLS[call.function.name](db, **args))
            except Exception as e: 
                result = f"Error: {e}"
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
    return "Sorry, I couldn't complete this. Let me transfer you to a human agent."