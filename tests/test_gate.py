import pytest

from agent.gate import AccessDenied, Session, check_access
from retail.db import load_db


@pytest.fixture(scope="module")
def db():
    return load_db()


def two_customers(db) -> tuple[str, str]:
    """Two user ids that both have at least one order."""
    a, b = [u.user_id for u in db.users.values() if u.orders][:2]
    return a, b


def test_requires_authentication(db):
    a, _ = two_customers(db)
    with pytest.raises(AccessDenied):
        check_access(Session(), {"order_id": db.users[a].orders[0]}, db)


def test_other_customers_order_is_denied(db):
    a, b = two_customers(db)
    with pytest.raises(AccessDenied):
        check_access(Session(user_id=a), {
                     "order_id": db.users[b].orders[0]}, db)


def test_other_customers_profile_is_denied(db):
    a, b = two_customers(db)
    with pytest.raises(AccessDenied):
        check_access(Session(user_id=a), {"user_id": b}, db)


def test_own_order_is_allowed(db):
    a, _ = two_customers(db)
    check_access(Session(user_id=a), {"order_id": db.users[a].orders[0]}, db)


def test_same_customer_twice_is_allowed():
    session = Session()
    session.authenticate("a")
    session.authenticate("a")


def test_second_customer_is_denied():
    session = Session()
    session.authenticate("a")
    with pytest.raises(AccessDenied):
        session.authenticate("b")
