from dataclasses import dataclass
from typing import Protocol

from retail.models import RetailDB
from retail.tools import TOOLS

REJECTED = (
    "The human reviewer rejected this action. Tell the customer it was not approved "
    "and offer a transfer to a human agent. Do not retry."
)


@dataclass
class ApprovalRequest:
    tool: str
    args: dict
    preview: str


class Approver(Protocol):
    def decide(self, request: ApprovalRequest) -> bool: ...


class AutoApprove:
    def decide(self, request: ApprovalRequest) -> bool:
        return True


class AutoReject:
    def decide(self, request: ApprovalRequest) -> bool:
        return False


class ConsoleApprover:
    def decide(self, request: ApprovalRequest) -> bool:
        print(f"\nTool: {request.tool}\nArgs: {request.args}\nChanges:\n{request.preview}")
        return input("Approve? [y/N] ").strip().lower() == "y"


class ApprovalPending(Exception):
    """Raised to pause the turn: a human must decide before the write runs."""

    def __init__(self, request: ApprovalRequest):
        super().__init__(f"approval pending for {request.tool}")
        self.request = request


class DeferredApprover:
    """HTTP approver: never decides now, pauses the turn instead."""

    def decide(self, request: ApprovalRequest) -> bool:
        raise ApprovalPending(request)


@dataclass
class PendingCall:
    call_id: str
    request: ApprovalRequest


def _diff(label: str, old_obj, new_obj) -> list[str]:
    """Fields that differ between two versions of the same object."""
    old, new = old_obj.model_dump(), new_obj.model_dump()
    return [f"{label}.{key}: {old[key]} -> {new[key]}" for key in old if old[key] != new[key]]


def describe_change(before: RetailDB, after: RetailDB, args: dict) -> str:
    """List the fields the action would change: the order and its owner."""
    lines: list[str] = []
    if "order_id" in args:
        order_id = args["order_id"]
        user_id = before.orders[order_id].user_id
        lines += _diff(f"order {order_id}", before.orders[order_id], after.orders[order_id])
    else:
        user_id = args["user_id"]
    lines += _diff(f"user {user_id}", before.users[user_id], after.users[user_id])
    return "\n".join(lines) or "No visible changes"


def preview_change(name: str, args: dict, db: RetailDB) -> str:
    """Run the write on a copy and describe what it would change. Raises if the write fails."""
    dry = db.model_copy(deep=True)
    TOOLS[name](dry, **args)
    return describe_change(db, dry, args)


def run_write(name: str, args: dict, db: RetailDB, approver: Approver):
    """Dry-run on a copy, ask the approver, then apply to the real db."""
    request = ApprovalRequest(name, args, preview_change(name, args, db))
    if not approver.decide(request):
        return REJECTED
    return TOOLS[name](db, **args)
