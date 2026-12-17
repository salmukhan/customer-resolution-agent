"""The one place where OpenAI clients are configured."""

import os
from functools import cache

from langfuse.openai import OpenAI

TIMEOUT_S = 20
MAX_RETRIES = 1


@cache
def openai_client() -> OpenAI:
    return OpenAI(timeout=TIMEOUT_S, max_retries=MAX_RETRIES)


@cache
def anthropic_compat_client() -> OpenAI:
    return OpenAI(
        api_key=os.environ["ANTHROPIC_API_KEY"],
        base_url="https://api.anthropic.com/v1/",
        timeout=20,
        max_retries=1,
    )


def usage_counts(usage) -> dict:
    details = getattr(usage, "prompt_tokens_details", None)
    return {
        "input_tokens": usage.prompt_tokens,
        "output_tokens": usage.completion_tokens,
        "cached_tokens": getattr(details, "cached_tokens", 0) or 0,
        "cache_write_tokens": getattr(details, "cache_write_tokens", 0) or 0,
    }
