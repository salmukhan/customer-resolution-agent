import pytest

from agent.approval import REJECTED, ApprovalRequest, DeferredApprover
from agent.gate import Session
from agent.loop import agent_turn, resume
from retail.db import db_hash, load_db
from tests.fakes import FakeClient, text, tool_call


@pytest.fixture(scope="module")
def base():
    return load_db()


@pytest.fixture
def db(base):
    return base.model_copy(deep=True)


@pytest.fixture
def setup(db):
    """A pending order, its owner's session, and a model that asks to cancel it."""
    order = next(o for o in db.orders.values() if o.status == "pending")
    args = {"order_id": order.order_id, "reason": "no longer needed"}
    session = Session(user_id=order.user_id)
    return order.order_id, args, session


def test_write_pauses_the_turn(db, setup):
    order_id, args, session = setup
    client = FakeClient(tool_call("call_1", "cancel_pending_order", args))
    before = db_hash(db)

    out = agent_turn(
        client,
        [],
        db,
        {"input": 0, "output": 0, "cached": 0, "cache_write": 0},
        session,
        DeferredApprover(),
    )

    assert isinstance(out, ApprovalRequest)
    assert session.pending.call_id == "call_1"
    assert db_hash(db) == before


def test_resume_approved_applies_and_continues(db, setup):
    order_id, args, session = setup
    client = FakeClient(tool_call("call_1", "cancel_pending_order", args), text("Cancelled."))
    messages, usage = [], {"input": 0, "output": 0, "cached": 0, "cache_write": 0}
    agent_turn(client, messages, db, usage, session, DeferredApprover())

    out = resume(client, messages, db, usage, session, approved=True, approver=DeferredApprover())

    assert out == "Cancelled."
    assert db.orders[order_id].status == "cancelled"
    assert session.pending is None
    # the model got its tool result
    assert messages[-2]["tool_call_id"] == "call_1"


def test_resume_rejected_keeps_db(db, setup):
    order_id, args, session = setup
    client = FakeClient(tool_call("call_1", "cancel_pending_order", args), text("Not approved."))
    messages, usage = [], {"input": 0, "output": 0, "cached": 0, "cache_write": 0}
    agent_turn(client, messages, db, usage, session, DeferredApprover())
    before = db_hash(db)

    resume(client, messages, db, usage, session, approved=False, approver=DeferredApprover())

    assert db_hash(db) == before
    assert messages[-2]["content"] == REJECTED
