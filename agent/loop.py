import json
import logging

from langfuse import get_client, observe, propagate_attributes
from langfuse.openai import OpenAI
from openai import APIError

from agent.approval import (
    ApprovalPending,
    ApprovalRequest,
    Approver,
    AutoApprove,
    AutoReject,
    PendingCall,
    run_write,
)
from agent.confirmation import find_confirmed, propose
from agent.fallback import call_with_fallback
from agent.gate import AUTH_TOOLS, AccessDenied, Session, check_access, check_grounded
from agent.handoff import STEP_LIMIT_REPLY, TRANSFER_TOOL, Handoff
from agent.prompt import SYSTEM_PROMPT
from agent.tool_schemas import AGENT_TOOL_SCHEMAS, REASON_FIELD
from agent.tools import AGENT_TOOLS
from config import AGENT_MODEL, FALLBACK_MODEL, FORCE_FALLBACK, chat_kwargs
from openai_client import anthropic_compat_client, usage_counts
from retail.models import RetailDB
from retail.tools import WRITE_TOOLS

MAX_STEPS = 10

SYSTEM_MESSAGE = {"role": "system", "content": SYSTEM_PROMPT}

FALLBACK_REPLY = (
    "The operator's decision has been applied, but I can't write a detailed answer "
    "right now. Please ask again in a moment."
)

logger = logging.getLogger(__name__)


def to_text(result) -> str:
    return result.model_dump_json() if hasattr(result, "model_dump_json") else str(result)


def last_customer_message(messages: list[dict]) -> str:
    return next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")


def run_tool(
    name: str, args: dict, db: RetailDB, session: Session, approver: Approver, customer_text: str
) -> str:
    check_access(session, args, db)
    if name in AUTH_TOOLS:
        check_grounded(args, customer_text)
    if name not in WRITE_TOOLS:
        raw = AGENT_TOOLS[name](db, **args)
    elif confirmed := find_confirmed(session.proposals, name, args, session.turn):
        session.proposals = tuple(p for p in session.proposals if p is not confirmed)
        raw = run_write(name, args, db, approver)
    else:
        proposal, raw = propose(name, args, db, session.turn)
        session.proposals = (*session.proposals, proposal)
    if name in AUTH_TOOLS:
        session.authenticate(raw)
    if name == TRANSFER_TOOL:
        session.handoff = Handoff(
            reason="customer_request", summary=args["summary"], user_id=session.user_id
        )
    return to_text(raw)


@observe(name="handle-customer-message", as_type="agent", capture_input=False)
def agent_turn(
    client: OpenAI,
    messages: list[dict],
    db: RetailDB,
    usage: dict,
    session: Session,
    approver: Approver,
) -> str | ApprovalRequest:
    """Call tools until the model replies with text. Appends every message to `messages`."""
    langfuse = get_client()
    langfuse.update_current_span(input=last_customer_message(messages))
    customer_messages = [m["content"] for m in messages if m["role"] == "user"]
    session.turn = len(customer_messages)
    customer_text = "\n".join(customer_messages)
    counter = 0
    while counter < MAX_STEPS:
        with propagate_attributes(user_id=session.user_id):
            request = dict(
                messages=[SYSTEM_MESSAGE, *messages],
                tools=AGENT_TOOL_SCHEMAS,
                parallel_tool_calls=True,
                name="decide-next-step",
            )
            resp, provider = call_with_fallback(
                lambda: client.chat.completions.create(**chat_kwargs(AGENT_MODEL), **request),
                lambda: anthropic_compat_client().chat.completions.create(
                    **chat_kwargs(FALLBACK_MODEL), **request
                ),
                force_fallback=FORCE_FALLBACK,
            )
            if provider == "fallback":
                usage["fallback_calls"] = usage.get("fallback_calls", 0) + 1
            counts = usage_counts(resp.usage)
            usage["input"] += counts["input_tokens"]
            usage["output"] += counts["output_tokens"]
            usage["cached"] += counts["cached_tokens"]
            usage["cache_write"] += counts["cache_write_tokens"]
            msg = resp.choices[0].message

            if not msg.tool_calls:
                messages.append({"role": "assistant", "content": msg.content})
                return msg.content

            messages.append(
                {
                    "role": "assistant",
                    "content": msg.content,
                    "tool_calls": [
                        {
                            "id": c.id,
                            "type": "function",
                            "function": {
                                "name": c.function.name,
                                "arguments": c.function.arguments,
                            },
                        }
                        for c in msg.tool_calls
                    ],
                }
            )
            counter += 1
            rejected = reject_batched_writes(msg.tool_calls)
            for call in msg.tool_calls:
                if call.id in rejected:
                    messages.append(
                        {"role": "tool", "tool_call_id": call.id, "content": rejected[call.id]}
                    )
                    continue
                name = call.function.name
                with langfuse.start_as_current_observation(
                    as_type="tool", name=name, metadata={"tool_call_id": call.id}
                ) as span:
                    try:
                        args = json.loads(call.function.arguments)
                        reason = args.pop(REASON_FIELD, None)
                        span.update(input=args, metadata={"call_reason": reason})
                        result = run_tool(name, args, db, session, approver, customer_text)
                    except AccessDenied as e:
                        result = f"Access denied: {e}"
                        span.update(level="WARNING", status_message=result)
                    except ApprovalPending as e:
                        session.pending = PendingCall(call.id, e.request)
                        span.update(
                            output={"status": "approval_pending", "preview": e.request.preview}
                        )
                        return e.request
                    except Exception as e:
                        result = f"Error: {e}"
                        span.update(level="ERROR", status_message=result)
                    span.update(output=result)
                messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
    last = last_customer_message(messages)
    session.handoff = Handoff(
        reason="step_limit",
        summary=f"Agent hit the step limit. Last customer message: {last}",
        user_id=session.user_id,
    )
    langfuse.update_current_span(level="WARNING", status_message="Step limit reached")
    return STEP_LIMIT_REPLY


@observe(name="resume-after-approval", as_type="agent", capture_input=False)
def resume(
    client: OpenAI,
    messages: list[dict],
    db: RetailDB,
    usage: dict,
    session: Session,
    approved: bool,
    approver: Approver,
) -> str | ApprovalRequest:
    """Finish the paused tool call with the human's decision, then continue the turn."""
    pending = session.pending
    if pending is None:
        raise ValueError("nothing to resume")
    langfuse = get_client()
    langfuse.update_current_span(
        input={"tool": pending.request.tool, "args": pending.request.args, "approved": approved}
    )
    session.pending = None
    with propagate_attributes(user_id=session.user_id):
        with langfuse.start_as_current_observation(
            as_type="tool",
            name=pending.request.tool,
            input=pending.request.args,
            metadata={"tool_call_id": pending.call_id, "approved": approved},
        ) as span:
            try:
                raw = run_write(
                    pending.request.tool,
                    pending.request.args,
                    db,
                    AutoApprove() if approved else AutoReject(),
                )
                result = to_text(raw)
            except Exception as e:
                result = f"Error: {e}"
                span.update(level="ERROR", status_message=result)
            span.update(output=result)
    messages.append({"role": "tool", "tool_call_id": pending.call_id, "content": result})
    try:
        return agent_turn(client, messages, db, usage, session, approver)
    except APIError:
        logger.exception("Model failed after an approved write")
        langfuse.update_current_span(
            level="WARNING", status_message="model unavailable after write"
        )
        messages.append({"role": "assistant", "content": FALLBACK_REPLY})
        return FALLBACK_REPLY


SOLO_TOOLS = {*WRITE_TOOLS, TRANSFER_TOOL}
SOLO_ERROR = "Error: {name} must be called alone. Call it again by itself in the next step."


def reject_batched_writes(calls: list) -> dict[str, str]:
    if len(calls) < 2:
        return {}
    res = {}
    for call in calls:
        if call.function.name in SOLO_TOOLS:
            res[call.id] = SOLO_ERROR.format(name=call.function.name)
    return res
