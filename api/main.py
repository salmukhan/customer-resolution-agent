import logging
import os
import uuid
from dataclasses import dataclass, field, replace
from functools import cache

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from langfuse import propagate_attributes
from langfuse.openai import OpenAI
from openai import APIError
from pydantic import BaseModel, Field

from agent.approval import ApprovalRequest, DeferredApprover
from agent.gate import Session
from agent.handoff import Handoff
from agent.loop import agent_turn, resume
from api.auth import require_api_token
from api.tracing import lifespan
from openai_client import openai_client
from retail.db import load_db
from retail.models import RetailDB

logger = logging.getLogger(__name__)

IS_PRODUCTION = os.environ.get("LANGFUSE_TRACING_ENVIRONMENT") == "production"

app = FastAPI(
    title="Customer Resolution Agent",
    lifespan=lifespan,
    telemetry={"tracing": False, "operation_spans": False},
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None if IS_PRODUCTION else "/redoc",
    openapi_url=None if IS_PRODUCTION else "/openapi.json",
)

MAX_TURNS = 20
MAX_MESSAGE_CHARS = 2000
MODEL_UNAVAILABLE = "The AI model is unavailable right now. Please try again in a minute."

protected = APIRouter(dependencies=[Depends(require_api_token)])


def get_client() -> OpenAI:
    return openai_client()


@cache
def base_db() -> RetailDB:
    return load_db()


@dataclass
class Conversation:
    db: RetailDB
    session: Session = field(default_factory=Session)
    messages: list[dict] = field(default_factory=list)
    usage: dict = field(
        default_factory=lambda: {"input": 0, "output": 0, "cached": 0, "cache_write": 0}
    )
    turns: int = 0


CONVERSATIONS: dict[str, Conversation] = {}
APPROVALS: dict[str, str] = {}
HANDOFFS: dict[str, Handoff] = {}


class ChatIn(BaseModel):
    conversation_id: str | None = None
    message: str = Field(max_length=MAX_MESSAGE_CHARS)


class DecisionIn(BaseModel):
    approved: bool


class ApprovalOut(BaseModel):
    id: str
    tool: str
    args: dict
    preview: str


class ChatOut(BaseModel):
    conversation_id: str
    reply: str | None = None
    approval: ApprovalOut | None = None
    handoff: bool = False


def to_out(cid: str, conv: Conversation, out: str | ApprovalRequest) -> ChatOut:
    handed_off = conv.session.handoff is not None
    if handed_off:
        HANDOFFS[cid] = conv.session.handoff
    if isinstance(out, ApprovalRequest):
        approval_id = conv.session.pending.call_id
        APPROVALS[approval_id] = cid
        return ChatOut(
            conversation_id=cid,
            handoff=handed_off,
            approval=ApprovalOut(id=approval_id, tool=out.tool, args=out.args, preview=out.preview),
        )
    return ChatOut(conversation_id=cid, reply=out, handoff=handed_off)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def ensure_turns_left(conv) -> None:
    if conv.turns >= MAX_TURNS:
        raise HTTPException(429, "Conversation limit reached. Start a new conversation.")


@protected.post("/chat")
def chat(body: ChatIn, client: OpenAI = Depends(get_client)) -> ChatOut:
    if body.conversation_id is None:
        cid = str(uuid.uuid4())
        conv = Conversation(db=base_db().model_copy(deep=True))
    else:
        cid = body.conversation_id
        conv = CONVERSATIONS.get(cid)
        if conv is None:
            raise HTTPException(404, "Conversation not found")
        if conv.session.pending is not None:
            raise HTTPException(409, "Approval pending: decide it first")
        if conv.session.handoff is not None:
            raise HTTPException(409, "Handed off to a human agent")
    ensure_turns_left(conv)
    n_messages, session_before = len(conv.messages), replace(conv.session)
    conv.turns += 1
    conv.messages.append({"role": "user", "content": body.message})
    try:
        with propagate_attributes(session_id=cid, user_id=conv.session.user_id):
            out = agent_turn(
                client, conv.messages, conv.db, conv.usage, conv.session, DeferredApprover()
            )
    except APIError:
        logger.exception("Model call failed in conversation %s", cid)
        conv.turns -= 1
        del conv.messages[n_messages:]
        conv.session = session_before
        raise HTTPException(503, MODEL_UNAVAILABLE)
    CONVERSATIONS[cid] = conv
    return to_out(cid, conv, out)


@protected.post("/approvals/{approval_id}")
def decide(approval_id: str, body: DecisionIn, client: OpenAI = Depends(get_client)) -> ChatOut:
    if approval_id not in APPROVALS:
        raise HTTPException(404, "Approval not found")
    cid = APPROVALS[approval_id]
    conv = CONVERSATIONS[cid]
    if conv.session.pending is None or conv.session.pending.call_id != approval_id:
        raise HTTPException(409, "Already decided")
    with propagate_attributes(session_id=cid, user_id=conv.session.user_id):
        out = resume(
            client,
            conv.messages,
            conv.db,
            conv.usage,
            conv.session,
            body.approved,
            DeferredApprover(),
        )
    return to_out(cid, conv, out)


@protected.get("/handoffs")
def handoffs() -> list[dict]:
    return [{"conversation_id": cid, **h.model_dump()} for cid, h in list(HANDOFFS.items())]


app.include_router(protected)
