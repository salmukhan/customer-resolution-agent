"""The one place where OpenAI clients are configured."""

from functools import cache

from langfuse.openai import OpenAI

TIMEOUT_S = 20
MAX_RETRIES = 1


@cache
def openai_client() -> OpenAI:
    return OpenAI(timeout=TIMEOUT_S, max_retries=MAX_RETRIES)
