import logging

from openai import APIConnectionError, AuthenticationError, InternalServerError, RateLimitError

FALLBACK_ERRORS = (APIConnectionError, RateLimitError, InternalServerError, AuthenticationError)

logger = logging.getLogger(__name__)


def call_with_fallback(primary, fallback, force_fallback: bool = False) -> tuple:
    if force_fallback:
        return fallback(), "fallback"
    try:
        return primary(), "primary"
    except FALLBACK_ERRORS:
        logger.warning("Primary LLM failed, using fallback", exc_info=True)
        return fallback(), "fallback"
