import pytest
from fastapi.testclient import TestClient

from api.auth import require_api_token
from api.main import APPROVALS, CONVERSATIONS, HANDOFFS, MODEL_UNAVAILABLE, app, base_db, get_client
from tests.fakes import FakeClient, model_down, text, tool_call


@pytest.fixture
def api():
    CONVERSATIONS.clear()
    APPROVALS.clear()
    app.dependency_overrides[get_client] = lambda: FakeClient()
    app.dependency_overrides[require_api_token] = lambda: None
    yield TestClient(app)
    app.dependency_overrides.clear()
    HANDOFFS.clear()


@pytest.fixture
def order():
    """A pending order and its owner's email."""
    db = base_db()
    o = next(o for o in db.orders.values() if o.status == "pending")
    return o.order_id, db.users[o.user_id].email


def use_model(order, *after):
    """The fake model logs the customer in and proposes the cancel (c2);
    after the customer's "yes" it calls the cancel again (c3), then says `after`."""
    order_id, email = order
    args = {"order_id": order_id, "reason": "no longer needed"}
    fake = FakeClient(
        tool_call("c1", "find_user_id_by_email", {"email": email}),
        tool_call("c2", "cancel_pending_order", args),
        text("This will cancel the order. Do you confirm?"),
        tool_call("c3", "cancel_pending_order", args),
        *after,
    )
    app.dependency_overrides[get_client] = lambda: fake


def ask_and_confirm(api, order):
    """Customer asks to cancel, then says yes. Returns the response to the "yes"."""
    _, email = order
    r = api.post("/chat", json={"message": f"Cancel my order. My email is {email}"})
    cid = r.json()["conversation_id"]
    return api.post("/chat", json={"conversation_id": cid, "message": "Yes"})


def test_chat_pauses_for_approval(api, order):
    use_model(order)
    r = ask_and_confirm(api, order)
    assert r.status_code == 200
    assert r.json()["approval"]["id"] == "c3"


def test_approve_applies_and_replies(api, order):
    use_model(order, text("Cancelled."))
    cid = ask_and_confirm(api, order).json()["conversation_id"]
    r = api.post("/approvals/c3", json={"approved": True})
    assert r.json()["reply"] == "Cancelled."
    assert CONVERSATIONS[cid].db.orders[order[0]].status == "cancelled"


def test_second_decision_is_conflict(api, order):
    use_model(order, text("Cancelled."))
    ask_and_confirm(api, order)
    api.post("/approvals/c3", json={"approved": True})
    r = api.post("/approvals/c3", json={"approved": True})
    assert r.status_code == 409


def test_chat_while_pending_is_conflict(api, order):
    use_model(order)
    cid = ask_and_confirm(api, order).json()["conversation_id"]
    r = api.post("/chat", json={"conversation_id": cid, "message": "hello?"})
    assert r.status_code == 409


def test_unknown_approval_is_not_found(api):
    r = api.post("/approvals/nope", json={"approved": True})
    assert r.status_code == 404


def test_handoff_reaches_inbox_and_blocks_chat(api):
    fake = FakeClient(
        tool_call("c1", "transfer_to_human_agents", {"summary": "Wants a human"}),
        text("Transferring you now."),
    )
    app.dependency_overrides[get_client] = lambda: fake

    r = api.post("/chat", json={"message": "human please"})
    assert r.json()["handoff"] is True
    cid = r.json()["conversation_id"]
    assert api.get("/handoffs").json()[0]["conversation_id"] == cid

    r = api.post("/chat", json={"conversation_id": cid, "message": "still there?"})
    assert r.status_code == 409


def test_model_error_is_503_and_undoes_the_turn(api):
    fake = FakeClient(
        text("Hello!"),
        tool_call("c1", "transfer_to_human_agents", {"summary": "Wants a human"}),
        model_down(),
    )
    app.dependency_overrides[get_client] = lambda: fake
    cid = api.post("/chat", json={"message": "hi"}).json()["conversation_id"]
    before = list(CONVERSATIONS[cid].messages)

    r = api.post("/chat", json={"conversation_id": cid, "message": "human please"})

    assert r.status_code == 503
    assert r.json() == {"detail": MODEL_UNAVAILABLE}
    conv = CONVERSATIONS[cid]
    assert conv.messages == before
    assert conv.turns == 1
    assert conv.session.handoff is None


def test_model_error_on_first_message_stores_nothing(api):
    app.dependency_overrides[get_client] = lambda: FakeClient(model_down())
    r = api.post("/chat", json={"message": "hi"})
    assert r.status_code == 503
    assert CONVERSATIONS == {}
