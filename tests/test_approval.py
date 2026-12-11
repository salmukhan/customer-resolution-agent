# tests/test_approval.py
import pytest

from agent.approval import REJECTED, AutoApprove, AutoReject, run_write
from retail.db import db_hash, load_db

CANCEL = "cancel_pending_order"


@pytest.fixture(scope="module")
def base():
    return load_db()


@pytest.fixture
def db(base):
    return base.model_copy(deep=True)


class SpyApprover:
    """Records requests, so a test can check whether a human was asked."""

    def __init__(self, answer: bool):
        self.answer = answer
        self.requests = []

    def decide(self, request) -> bool:
        self.requests.append(request)
        return self.answer


def order_with_status(db, status: str) -> str:
    """First order id with the given status."""
    return next(o.order_id for o in db.orders.values() if o.status == status)


def cancel_args(order_id: str) -> dict:
    return {"order_id": order_id, "reason": "no longer needed"}


def test_approve_changes_db(db):
    order_id = order_with_status(db, "pending")
    run_write(CANCEL, cancel_args(order_id), db, AutoApprove())
    assert db.orders[order_id].status == "cancelled"


def test_reject_keeps_db(db):
    order_id = order_with_status(db, "pending")
    before = db_hash(db)
    result = run_write(CANCEL, cancel_args(order_id), db, AutoReject())
    assert result == REJECTED
    assert db_hash(db) == before


def test_ineligible_action_never_asks_human(db):
    order_id = order_with_status(db, "delivered")
    spy = SpyApprover(answer=True)
    before = db_hash(db)
    with pytest.raises(ValueError):
        run_write(CANCEL, cancel_args(order_id), db, spy)
    assert spy.requests == []
    assert db_hash(db) == before


def test_preview_shows_status_change(db):
    order_id = order_with_status(db, "pending")
    spy = SpyApprover(answer=False)
    run_write(CANCEL, cancel_args(order_id), db, spy)
    assert "status: pending -> cancelled" in spy.requests[0].preview
