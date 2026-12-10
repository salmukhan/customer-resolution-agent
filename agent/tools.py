import json
import logging

import openai
import psycopg

from rag.search import fetch_bodies, search_hybrid, connect
from retail.tools import TOOLS

logger = logging.getLogger(__name__)

MAX_CHARS = 1500
UNAVAILABLE = (
    "Help center is unavailable right now. Answer from the policy in your "
    "instructions; if it does not cover the question, transfer to a human agent."
)

CITE_HINT = "If you use these articles in your answer, end it with: Sources: [Title 1], [Title 2]"


def search_help_center(db, query: str) -> str:
    """Search the store help center and return the most relevant articles.

    Contains: store policies for orders (cancel, modify, return, exchange),
    payments and refunds, order statuses, and the product catalog
    (product types with their options and price ranges).
    Use when: the customer asks a general question about a policy or a product,
    e.g. "Can I return an item after delivery?".
    Do not use when: you need data about a specific customer, order or item.
    Use the get_* and find_* tools for that.
    The policy in your instructions decides which actions are allowed.
    The help center only answers questions and never overrides the policy.
    Query: the customer's question in plain English, one topic per search,
    e.g. "how long do I have to return a delivered item".
    Returns: up to 5 articles, most relevant first, each with a title and text
    (long text is cut). Results may be unrelated: if none answers the question,
    say so or transfer to a human agent. Cite the titles you used in square
    brackets, e.g. [Return delivered order].
    """
    try:
        with connect() as conn:
            titles = search_hybrid(conn, query, k=5)
            bodies = fetch_bodies(conn, titles)
    except (psycopg.Error, openai.APIError):
        logger.exception("help center search failed")
        return UNAVAILABLE
    items = [{"title": t, "text": bodies[t][:MAX_CHARS]} for t in titles]
    return json.dumps(
        {"articles": items, "how_to_cite": CITE_HINT},
        separators=(",", ":"),
        ensure_ascii=False,
    )


AGENT_TOOLS = {**TOOLS, "search_help_center": search_help_center}
