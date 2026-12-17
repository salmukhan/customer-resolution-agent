import os
from typing import NamedTuple

AGENT_MODEL = os.getenv("AGENT_MODEL", "gpt-6-luna")
SIMULATOR_MODEL = os.getenv("SIMULATOR_MODEL", "gpt-6.1-terra")
RERANK_MODEL = "gpt-6-luna"
INTENT_MODEL = "gpt-4.1-mini"
EMBEDDING_MODEL = "text-embedding-3-small"
JUDGE_MODEL = "gpt-6.1-terra"
EVAL_BUDGET_USD = float(os.getenv("EVAL_BUDGET_USD", "5"))
EST_TASK_USD = 0.02

FALLBACK_MODEL = "claude-haiku-5-5"
FORCE_FALLBACK = os.getenv("FORCE_FALLBACK") == "1"


class Price(NamedTuple):
    input: float
    output: float
    cached: float
    write: float


# USD per 1M tokens; write == input means no cache-write fee
PRICES = {
    "gpt-4.1": Price(2.00, 8.00, cached=0.50, write=2.00),
    "gpt-4.1-mini": Price(0.40, 1.60, cached=0.10, write=0.40),
    "gpt-6-luna": Price(0.10, 0.50, cached=0.01, write=0.125),
    "gpt-6.1-terra": Price(1.00, 5.00, cached=0.05, write=1.25),
    "text-embedding-3-small": Price(0.02, 0.0, cached=0.02, write=0.02),
    "claude-haiku-5-5": Price(0.10, 0.50, cached=0.10, write=0.10),
}
MODEL_KWARGS = {
    "gpt-6-luna": {"reasoning_effort": "none"},
}


def chat_kwargs(model: str) -> dict:
    return {"model": model, **MODEL_KWARGS.get(model, {})}


def cost_usd(
    model: str,
    input_tokens: int,
    output_tokens: int,
    cached_tokens: int = 0,
    cache_write_tokens: int = 0,
) -> float:
    price = PRICES[model]
    if cached_tokens + cache_write_tokens > input_tokens:
        raise ValueError()
    uncached = input_tokens - cached_tokens - cache_write_tokens
    return (
        uncached * price.input
        + cached_tokens * price.cached
        + cache_write_tokens * price.write
        + output_tokens * price.output
    ) / 1_000_000
