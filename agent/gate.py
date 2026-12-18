from dataclasses import dataclass

from agent.approval import PendingCall
from agent.confirmation import Proposal
from agent.handoff import Handoff
from retail.models import RetailDB

AUTH_TOOLS = {"find_user_id_by_email", "find_user_id_by_name_zip"}

NOT_AUTHENTICATED = (
    "Customer is not authenticated. Ask for their email, or first name, last name and zip, "
    "then call find_user_id_by_email or find_user_id_by_name_zip."
)
OTHER_CUSTOMER = (
    "This conversation is about another customer. Policy: one customer per conversation."
)
ORDER_NOT_FOUND = (
    "Order not found for the authenticated customer. "
    "Ask the customer to check the order ID or call get_user_details to see their orders."
)


class AccessDenied(Exception):
    """Raised by the gate. The loop returns the message to the model as a tool error."""


@dataclass
class Session:
    user_id: str | None = None
    pending: PendingCall | None = None
    handoff: Handoff | None = None
    proposals: tuple[Proposal, ...] = ()
    turn: int = 0

    def authenticate(self, user_id: str) -> None:
        if self.user_id is None:
            self.user_id = user_id
        elif self.user_id != user_id:
            raise AccessDenied(OTHER_CUSTOMER)


def check_access(session: Session, args: dict, db: RetailDB) -> None:
    """Raise AccessDenied unless the call touches only the authenticated customer's data."""
    if "user_id" not in args and "order_id" not in args:
        return
    if session.user_id is None:
        raise AccessDenied(NOT_AUTHENTICATED)
    if "user_id" in args and args["user_id"] != session.user_id:
        raise AccessDenied(OTHER_CUSTOMER)
    if "order_id" in args:
        order = db.orders.get(args["order_id"])
        if order is None or order.user_id != session.user_id:
            raise AccessDenied(ORDER_NOT_FOUND)


NOT_FROM_CUSTOMER = (
    "Use only values the customer typed in this conversation. Ask the customer for their email, "
    "or first name, last name and zip."
)


def check_grounded(args: dict, customer_text: str) -> None:
    """Raise AccessDenied unless every argument value appears in what the customer typed."""
    customer = customer_text.casefold()
    for value in args.values():
        text = str(value).strip().casefold()
        if not text:
            raise AccessDenied(NOT_FROM_CUSTOMER)
        elif text not in customer:
            raise AccessDenied(NOT_FROM_CUSTOMER)
