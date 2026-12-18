import pytest
from fastapi.testclient import TestClient

from agent.approval import AutoApprove, DeferredApprover
from agent.confirmation import Proposal
from agent.gate import Session
from agent.loop import agent_turn, resume
from agent.tools import AGENT_TOOLS
from api.auth import require_api_token
from api.main import APPROVALS, CONVERSATIONS, HANDOFFS, app, base_db, get_client
from retail.db import load_db
from retail.tools import TOOLS
from tests.fakes import FakeClient, model_down, text, tool_call


@pytest.fixture(scope="module")
def base():
    return load_db()


@pytest.fixture
def db(base):
    return base.model_copy(deep=True)


@pytest.fixture
def pending(db):
    """A pending order, its cancel args, and its owner's session with the cancel already
    proposed in an earlier turn, so the customer's next message confirms it."""
    order = next(o for o in db.orders.values() if o.status == "pending")
    args = {"order_id": order.order_id, "reason": "no longer needed"}
    proposal = Proposal("cancel_pending_order", args, turn=0)
    return order.order_id, args, Session(user_id=order.user_id, proposals=(proposal,))


@pytest.fixture
def api():
    CONVERSATIONS.clear()
    APPROVALS.clear()
    HANDOFFS.clear()
    app.dependency_overrides[require_api_token] = lambda: None
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()
    CONVERSATIONS.clear()
    APPROVALS.clear()
    HANDOFFS.clear()


def new_usage() -> dict:
    return {"input": 0, "output": 0, "cached": 0, "cache_write": 0}


def customer(content: str) -> list[dict]:
    return [{"role": "user", "content": content}]


def tool_result(messages: list[dict], call_id: str) -> str:
    return next(
        m["content"] for m in messages if m["role"] == "tool" and m["tool_call_id"] == call_id
    )


def unanswered_calls(messages: list[dict]) -> set[str]:
    asked = {
        call["id"] for m in messages if m["role"] == "assistant" for call in m.get("tool_calls", [])
    }
    answered = {m["tool_call_id"] for m in messages if m["role"] == "tool"}
    return asked - answered


def with_raw_arguments(response, arguments: str):
    response.choices[0].message.tool_calls[0].function.arguments = arguments
    return response


def test_text_answer_is_returned_and_appended_once(db):
    messages = customer("Hi")
    client = FakeClient(text("Hello! How can I help?"))

    out = agent_turn(client, messages, db, new_usage(), Session(), AutoApprove())

    assert out == "Hello! How can I help?"
    assert messages[1:] == [{"role": "assistant", "content": "Hello! How can I help?"}]


def test_call_reason_is_removed_before_the_tool_runs(db, monkeypatch):
    received = []
    monkeypatch.setitem(AGENT_TOOLS, "calculate", lambda db, **kwargs: received.append(kwargs))
    client = FakeClient(
        tool_call("c1", "calculate", {"expression": "2 + 2", "call_reason": "Add the prices."}),
        text("It is 4."),
    )

    agent_turn(client, customer("2 + 2?"), db, new_usage(), Session(), AutoApprove())

    assert received == [{"expression": "2 + 2"}]


def test_tool_value_error_goes_back_to_the_model(db):
    messages = customer("What is 1 / 0?")
    client = FakeClient(
        tool_call("c1", "calculate", {"expression": "1 / 0"}),
        text("That can't be calculated."),
    )

    out = agent_turn(client, messages, db, new_usage(), Session(), AutoApprove())

    assert tool_result(messages, "c1") == "Error: Division by zero"
    assert out == "That can't be calculated."


def test_unknown_tool_is_an_error_result(db):
    messages = customer("Hi")
    client = FakeClient(tool_call("c1", "no_such_tool", {}), text("Sorry."))

    out = agent_turn(client, messages, db, new_usage(), Session(), AutoApprove())

    assert tool_result(messages, "c1").startswith("Error: ")
    assert out == "Sorry."


def test_invalid_json_arguments_are_an_error_result(db):
    messages = customer("2 + 2?")
    broken = with_raw_arguments(tool_call("c1", "calculate", {}), '{"expression": "2 + 2"')
    client = FakeClient(broken, text("Sorry."))

    out = agent_turn(client, messages, db, new_usage(), Session(), AutoApprove())

    assert tool_result(messages, "c1").startswith("Error: ")
    assert out == "Sorry."


def test_resume_survives_model_failure_after_approved_write(db, pending):
    order_id, args, session = pending
    client = FakeClient(tool_call("call_1", "cancel_pending_order", args), model_down())
    messages, usage = customer("Cancel it"), new_usage()
    agent_turn(client, messages, db, usage, session, DeferredApprover())

    out = resume(client, messages, db, usage, session, approved=True, approver=DeferredApprover())

    assert isinstance(out, str) and out.strip()
    assert db.orders[order_id].status == "cancelled"
    assert session.pending is None
    assert unanswered_calls(messages) == set()
    assert messages[-1]["role"] == "assistant"


def test_resume_survives_write_tool_crash(db, pending, monkeypatch):
    _, args, session = pending
    client = FakeClient(tool_call("call_1", "cancel_pending_order", args), text("That failed."))
    messages, usage = customer("Cancel it"), new_usage()
    agent_turn(client, messages, db, usage, session, DeferredApprover())

    def crash(db, **kwargs):
        raise RuntimeError("tool bug")

    monkeypatch.setitem(TOOLS, "cancel_pending_order", crash)

    resume(client, messages, db, usage, session, approved=True, approver=DeferredApprover())

    assert "call_1" in {m["tool_call_id"] for m in messages if m["role"] == "tool"}


def test_approval_survives_model_failure_after_the_write(api):
    db = base_db()
    order = next(o for o in db.orders.values() if o.status == "pending")
    email = db.users[order.user_id].email
    args = {"order_id": order.order_id, "reason": "no longer needed"}
    fake = FakeClient(
        tool_call("c1", "find_user_id_by_email", {"email": email}),
        tool_call("c2", "cancel_pending_order", args),
        text("This will cancel the order. Do you confirm?"),
        tool_call("c3", "cancel_pending_order", args),
        model_down(),
        text("Anything else?"),
    )
    app.dependency_overrides[get_client] = lambda: fake
    r = api.post("/chat", json={"message": f"Cancel my order. My email is {email}"})
    cid = r.json()["conversation_id"]
    r = api.post("/chat", json={"conversation_id": cid, "message": "Yes"})
    assert r.json()["approval"]["id"] == "c3"

    r = api.post("/approvals/c3", json={"approved": True})

    assert r.status_code == 200
    assert r.json()["reply"]
    r = api.post("/chat", json={"conversation_id": cid, "message": "Thanks"})
    assert r.status_code != 409
