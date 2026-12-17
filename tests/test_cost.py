from types import SimpleNamespace

import pytest

from config import PRICES, cost_usd
from openai_client import usage_counts


def test_no_cache_matches_old_formula():
    assert cost_usd("gpt-6-luna", 10_000, 500) == pytest.approx(0.00125)


def test_cached_and_write_tokens_use_their_rates():
    cost = cost_usd("gpt-6-luna", 10_000, 500, cached_tokens=8_000, cache_write_tokens=1_000)
    assert cost == pytest.approx(0.000555)


def test_fully_cached_input_is_ten_times_cheaper():
    cached = cost_usd("gpt-6-luna", 10_000, 0, cached_tokens=10_000)
    plain = cost_usd("gpt-6-luna", 10_000, 0)
    assert cached == pytest.approx(plain / 10)


def test_cache_tokens_cannot_exceed_input():
    with pytest.raises(ValueError):
        cost_usd("gpt-6-luna", 1_000, 0, cached_tokens=800, cache_write_tokens=300)


def test_unknown_model_fails_loudly():
    with pytest.raises(KeyError):
        cost_usd("gpt-unknown", 1, 1)


def test_every_price_has_sane_cache_rates():
    for price in PRICES.values():
        assert price.cached <= price.input <= price.write


def test_usage_counts_reads_cache_fields():
    details = SimpleNamespace(cached_tokens=8_000, cache_write_tokens=1_000)
    usage = SimpleNamespace(
        prompt_tokens=10_000, completion_tokens=500, prompt_tokens_details=details
    )
    assert usage_counts(usage) == {
        "input_tokens": 10_000,
        "output_tokens": 500,
        "cached_tokens": 8_000,
        "cache_write_tokens": 1_000,
    }


def test_usage_counts_without_details():
    usage = SimpleNamespace(prompt_tokens=100, completion_tokens=5, prompt_tokens_details=None)
    assert usage_counts(usage)["cached_tokens"] == 0
