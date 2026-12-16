import os

AGENT_MODEL = os.getenv("AGENT_MODEL", "gpt-6-luna")
SIMULATOR_MODEL = os.getenv("SIMULATOR_MODEL", "gpt-6.1-terra")
RERANK_MODEL = "gpt-6-luna"
INTENT_MODEL = "gpt-4.1-mini"
EMBEDDING_MODEL = "text-embedding-3-small"
JUDGE_MODEL = "gpt-6.1-terra"
EVAL_BUDGET_USD = float(os.getenv("EVAL_BUDGET_USD", "5"))
EST_TASK_USD = 0.02

# USD per 1M tokens: (input, output)
PRICES = {
    "gpt-4.1": (2.00, 8.00),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-6-luna": (0.10, 0.50),
    "gpt-6.1-terra": (1.00, 5.00),
    "gpt-6.2-sol": (2.00, 10.00),
    "gpt-6.3-astra": (8.00, 40.00),
    "text-embedding-3-small": (0.02, 0.0),
}

MODEL_KWARGS = {
    "gpt-6-luna": {"reasoning_effort": "none"},
}


def chat_kwargs(model: str) -> dict:
    return {"model": model, **MODEL_KWARGS.get(model, {})}


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = PRICES[model]
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000
