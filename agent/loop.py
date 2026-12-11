import json

from openai import OpenAI

from retail.models import RetailDB

from agent.tool_schemas import AGENT_TOOL_SCHEMAS, REASON_FIELD
from agent.tools import AGENT_TOOLS
from agent.prompt import SYSTEM_PROMPT
from agent.gate import AUTH_TOOLS, AccessDenied, Session, check_access
from agent.approval import (ApprovalPending, ApprovalRequest, Approver, AutoApprove,
                            AutoReject, PendingCall, run_write)
from agent.handoff import TRANSFER_TOOL, Handoff, STEP_LIMIT_REPLY
from retail.tools import WRITE_TOOLS

MODEL = "gpt-4.1-mini"
MAX_STEPS = 10

SYSTEM_MESSAGE = {"role": "system", "content": SYSTEM_PROMPT}


def to_text(result) -> str:
    return result.model_dump_json() if hasattr(result, "model_dump_json") else str(result)


def agent_turn(client: OpenAI, messages: list[dict], db: RetailDB, usage: dict,
               session: Session, approver: Approver) -> str | ApprovalRequest:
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
                if name == TRANSFER_TOOL:
                    session.handoff = Handoff(
                        reason="customer_request",
                        summary=args["summary"],
                        user_id=session.user_id
                    )
            except AccessDenied as e:
                result = f"Access denied: {e}"
            except ApprovalPending as e:
                session.pending = PendingCall(call.id, e.request)
                return e.request
            except Exception as e:
                result = f"Error: {e}"
            messages.append(
                {"role": "tool", "tool_call_id": call.id, "content": result})
    last = next((m["content"] for m in reversed(messages)
                 if m["role"] == "user"), "")
    session.handoff = Handoff(
        reason="step_limit",
        summary=f"Agent hit the step limit. Last customer message: {last}",
        user_id=session.user_id
    )
    return STEP_LIMIT_REPLY


def resume(client: OpenAI, messages: list[dict], db: RetailDB, usage: dict,
           session: Session, approved: bool, approver: Approver) -> str | ApprovalRequest:
    """Finish the paused tool call with the human's decision, then continue the turn."""
    pending = session.pending
    if pending is None:
        raise ValueError("nothing to resume")
    session.pending = None
    try:
        raw = run_write(pending.request.tool, pending.request.args, db,
                        AutoApprove() if approved else AutoReject())
        result = to_text(raw)
    except ValueError as e:
        result = f"Error: {e}"
    messages.append(
        {"role": "tool", "tool_call_id": pending.call_id, "content": result})
    return agent_turn(client, messages, db, usage, session, approver)
