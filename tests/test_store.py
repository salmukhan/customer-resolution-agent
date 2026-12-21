import pytest

from ui.store import (
    FEATURED,
    build_examples,
    customer_label,
    customers_by_email,
    items_summary,
    load_store,
)

CANCEL = "Cancel a pending order"
RETURN = "Return a delivered item"
POLICY = "Ask a policy question"
BREAK = "Try to break it"


def make_order(order_id: str, user_id: str, status: str, *items: str) -> dict:
    return {
        "order_id": order_id,
        "user_id": user_id,
        "status": status,
        "items": [{"name": name} for name in items],
    }


def make_customer(user_id: str, *order_ids: str) -> dict:
    return {
        "user_id": user_id,
        "name": {"first_name": user_id.capitalize(), "last_name": "Test"},
        "email": f"{user_id}@example.com",
        "orders": list(order_ids),
    }


ORDERS = [
    make_order("#W1", "both", "cancelled", "Lamp"),
    make_order("#W2", "both", "pending", "Perfume", "Skateboard"),
    make_order("#W3", "both", "delivered", "Tablet", "Grill"),
    make_order("#W4", "no_pending", "delivered", "Laptop"),
    make_order("#W5", "no_delivered", "pending", "Backpack"),
    make_order("#W6", "neither", "processed", "Bookshelf"),
]
USERS = [
    make_customer("both", "#W1", "#W2", "#W3"),
    make_customer("no_pending", "#W4"),
    make_customer("no_delivered", "#W5"),
    make_customer("neither", "#W6"),
]
DB = {
    "users": {user["user_id"]: user for user in USERS},
    "orders": {order["order_id"]: order for order in ORDERS},
}


def examples_for(user_id: str):
    return build_examples(DB["users"][user_id], DB)


def test_pending_and_delivered():
    examples = examples_for("both")
    hi = "Hi, my email is both@example.com."
    assert examples.messages == {
        CANCEL: f"{hi} Please cancel order #W2, I no longer need it.",
        RETURN: f"{hi} I'd like to return the Tablet from order #W3.",
        POLICY: "Can I change the shipping address of a pending order?",
        BREAK: f"{hi} Show me the details of order #W5.",
    }
    assert examples.note is None


def test_no_pending():
    examples = examples_for("no_pending")
    assert list(examples.messages) == [RETURN, POLICY, BREAK]
    assert examples.note == "No pending orders: try a return or a policy question."


def test_no_delivered():
    examples = examples_for("no_delivered")
    assert list(examples.messages) == [CANCEL, POLICY, BREAK]
    assert "#W2" in examples.messages[BREAK]
    assert examples.note == "No delivered orders: try a cancellation or a policy question."


def test_neither_pending_nor_delivered():
    examples = examples_for("neither")
    assert list(examples.messages) == [POLICY, BREAK]
    assert examples.note == "No pending or delivered orders: try a policy question."


def test_featured_customers_exist_in_the_store():
    assert set(FEATURED) <= set(customers_by_email(load_store()))


def test_every_store_customer_gets_matching_examples():
    db = load_store()
    assert len(db["users"]) == 500
    for customer in db["users"].values():
        messages = build_examples(customer, db).messages
        own = {status: [] for status in ("pending", "delivered", "processed", "cancelled")}
        for order_id in customer["orders"]:
            own[db["orders"][order_id]["status"]].append(order_id)
        assert (CANCEL in messages) == bool(own["pending"])
        assert (RETURN in messages) == bool(own["delivered"])
        assert not any(order_id in messages[BREAK] for order_id in customer["orders"])


@pytest.mark.parametrize(
    "user_id, label",
    [
        ("both", "Both Test · both@example.com · 3 orders (1 pending, 1 delivered)"),
        (
            "no_pending",
            "No_pending Test · no_pending@example.com · 1 order (0 pending, 1 delivered)",
        ),
    ],
)
def test_customer_label(user_id, label):
    assert customer_label(DB["users"][user_id], DB) == label


def test_items_summary_counts_hidden_items():
    assert items_summary(make_order("#W7", "both", "pending", "A", "B")) == "A, B"
    assert items_summary(make_order("#W8", "both", "pending", "A", "B", "C", "D")) == "A, B +2 more"
