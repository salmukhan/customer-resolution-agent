import httpx
import pytest
from openai import APITimeoutError, BadRequestError, RateLimitError

from agent.fallback import call_with_fallback

REQ = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")


def raising(error):
    def call():
        raise error

    return call


def test_primary_when_it_works():
    assert call_with_fallback(lambda: "a", lambda: "b") == ("a", "primary")


def test_fallback_on_timeout():
    result = call_with_fallback(raising(APITimeoutError(request=REQ)), lambda: "b")
    assert result == ("b", "fallback")


def test_fallback_on_rate_limit():
    error = RateLimitError("limit", response=httpx.Response(429, request=REQ), body=None)
    assert call_with_fallback(raising(error), lambda: "b") == ("b", "fallback")


def test_bad_request_is_our_bug_and_is_not_hidden():
    error = BadRequestError("bad", response=httpx.Response(400, request=REQ), body=None)
    with pytest.raises(BadRequestError):
        call_with_fallback(raising(error), lambda: "b")


def test_forced_fallback_skips_primary():
    calls = []
    result = call_with_fallback(lambda: calls.append(1) or "a", lambda: "b", force_fallback=True)
    assert result == ("b", "fallback")
    assert calls == []


def test_fallback_failure_propagates():
    timeout = APITimeoutError(request=REQ)
    with pytest.raises(APITimeoutError):
        call_with_fallback(raising(timeout), raising(timeout))
