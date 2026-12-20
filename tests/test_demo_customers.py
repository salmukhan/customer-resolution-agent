import pytest

from retail.db import load_db
from ui.demo_customers import DEMO_CUSTOMERS


@pytest.fixture(scope="module")
def db():
    return load_db()


@pytest.fixture(params=DEMO_CUSTOMERS, ids=lambda customer: customer.email)
def customer(request):
    return request.param


def db_user(db, customer):
    """The only store customer with this card's email."""
    [user] = [u for u in db.users.values() if u.email == customer.email]
    return user


def test_three_different_customers():
    assert len({c.email for c in DEMO_CUSTOMERS}) == 3


def test_name_and_zip_match(db, customer):
    user = db_user(db, customer)
    assert customer.name == f"{user.name.first_name} {user.name.last_name}"
    assert customer.zip == user.address.zip


@pytest.mark.parametrize("status", ["pending", "delivered"])
def test_order_matches(db, customer, status):
    card_order = getattr(customer, status)
    user = db_user(db, customer)
    order = db.orders[card_order.order_id]
    assert card_order.order_id in user.orders
    assert order.user_id == user.user_id
    assert order.status == status
    assert 1 <= len(card_order.items) <= 2
    assert set(card_order.items) <= {item.name for item in order.items}
    assert len(card_order.items) + card_order.more == len(order.items)
