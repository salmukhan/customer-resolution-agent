import pytest

from agent.approval import AutoApprove
from agent.gate import Session
from agent.handoff import STEP_LIMIT_REPLY
from agent.loop import MAX_STEPS, agent_turn
from retail.db import load_db
from tests.fakes import FakeClient, text, tool_call


@pytest.fixture(scope="module")
def db():
    return load_db()


def usage():
    return {"input": 0, "output": 0}


def test_transfer_tool_creates_handoff(db):
    session = Session(user_id="u1")
    client = FakeClient(
        tool_call("c1", "transfer_to_human_agents", {
                  "summary": "Wants refund to PayPal"}),
        text("YOU ARE BEING TRANSFERRED TO A HUMAN AGENT. PLEASE HOLD ON."),
    )
    agent_turn(client, [], db, usage(), session, AutoApprove())
    assert session.handoff.reason == "customer_request"
    assert session.handoff.summary == "Wants refund to PayPal"


def test_step_limit_escalates(db):
    session = Session()
    looping = [tool_call(f"c{i}", "list_all_product_types", {})
               for i in range(MAX_STEPS)]
    messages = [{"role": "user", "content": "help me"}]
    out = agent_turn(FakeClient(*looping), messages, db,
                     usage(), session, AutoApprove())
    assert out == STEP_LIMIT_REPLY
    assert session.handoff.reason == "step_limit"
    assert "help me" in session.handoff.summary
