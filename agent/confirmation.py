from dataclasses import dataclass

from agent.approval import preview_change
from retail.models import RetailDB

CONFIRM_FIRST = (
    "Not done yet. Show the customer what will change and ask for an explicit yes:\n"
    "{preview}\n"
    "Only after the customer confirms, call {tool} again with exactly the same arguments."
)


@dataclass
class Proposal:
    tool: str
    args: dict
    turn: int


def is_confirmed(proposal: Proposal | None, tool: str, args: dict, turn: int) -> bool:
    """Same action as proposed, and the customer has written since."""
    return (
        proposal is not None
        and proposal.tool == tool
        and proposal.args == args
        and turn > proposal.turn
    )


def propose(tool: str, args: dict, db: RetailDB, turn: int) -> tuple[Proposal, str]:
    """Dry-run the write and return the proposal plus the message for the model."""
    preview = preview_change(tool, args, db)
    proposal = Proposal(tool, args, turn)
    return (proposal, CONFIRM_FIRST.format(preview=preview, tool=tool))


def find_confirmed(
    proposals: tuple[Proposal, ...], tool: str, args: dict, turn: int
) -> Proposal | None:
    """The proposal this call confirms, if any."""
    return next((p for p in proposals if is_confirmed(p, tool, args, turn)), None)
