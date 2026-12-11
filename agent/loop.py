import json

from openai import OpenAI

from retail.models import RetailDB

from agent.tool_schemas import AGENT_TOOL_SCHEMAS, REASON_FIELD
from agent.tools import AGENT_TOOLS
from agent.prompt import SYSTEM_PROMPT
from agent.gate import AUTH_TOOLS, AccessDenied, Session, check_access
from agent.approval import run_write, Approver, WRITE_TOOLS

MODEL = "gpt-4.1-mini"
MAX_STEPS = 10

SYSTEM_MESSAGE = {"role": "system", "content": SYSTEM_PROMPT}


def to_text(result) -> str:
    return result.model_dump_json() if hasattr(result, "model_dump_json") else str(result)


def agent_turn(client: OpenAI, messages: list[dict], db: RetailDB, usage: dict,
               session: Session, approver: Approver) -> str:
    """Call tools until the model replies with text. Appends every message to `messages`."""
    for _ in range(MAX_STEPS):
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[SYSTEM_MESSAGE, *messages],
            tools=AGENT_TOOL_SCHEMAS,
            parallel_tool_calls=False,
        )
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
            name = call.function.name
            try:
                args = json.loads(call.function.arguments)
                args.pop(REASON_FIELD, None)
                check_access(session, args, db)
                raw = (run_write(name, args, db, approver) if name in WRITE_TOOLS
                       else AGENT_TOOLS[name](db, **args))
                if name in AUTH_TOOLS:
                    session.authenticate(raw)
                result = to_text(raw)
            except AccessDenied as e:
                result = f"Access denied: {e}"
            except Exception as e:
                result = f"Error: {e}"
            messages.append(
                {"role": "tool", "tool_call_id": call.id, "content": result})
    return "Sorry, I couldn't complete this. Let me transfer you to a human agent."
