from typing import Literal

from pydantic import BaseModel

TRANSFER_TOOL = "transfer_to_human_agents"
STEP_LIMIT_REPLY = "Sorry, I couldn't complete this. Let me transfer you to a human agent."


class Handoff(BaseModel):
    """A ticket for the human operator: why the agent stopped and what the customer wants."""

    reason: Literal["customer_request", "step_limit"]
    summary: str
    user_id: str | None = None
