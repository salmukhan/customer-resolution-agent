import json
from contextlib import nullcontext

import pytest

import agent.tools as tools
from agent.tool_schemas import AGENT_TOOL_SCHEMAS
from agent.tools import EMPTY_QUERY, MAX_CHARS, TRUNCATED, clip, search_help_center


def fake_help_center(monkeypatch, bodies: dict[str, str]) -> None:
    monkeypatch.setattr(tools, "connect", lambda: nullcontext(None))
    monkeypatch.setattr(tools, "search_hybrid", lambda conn, q, k: list(bodies))
    monkeypatch.setattr(tools, "fetch_bodies", lambda conn, titles: bodies)


@pytest.mark.parametrize("query", ["", "   ", "\n\t"])
def test_blank_query_asks_for_the_question(monkeypatch, query):
    monkeypatch.setattr(tools, "connect", lambda: pytest.fail("searched"))
    with pytest.raises(ValueError) as exc:
        search_help_center(None, query)
    assert str(exc.value) == EMPTY_QUERY
    assert "customer's question" in EMPTY_QUERY


def test_schema_requires_a_non_empty_query():
    schema = next(s for s in AGENT_TOOL_SCHEMAS
                  if s["function"]["name"] == "search_help_center")
    assert schema["function"]["parameters"]["properties"]["query"]["minLength"] == 1


def test_long_article_is_cut_at_a_line_break_and_marked(monkeypatch):
    long_body = "\n".join(f"- variant {i}: color black, size large" for i in range(100))
    fake_help_center(monkeypatch, {"Long": long_body, "Short": "Short text."})

    articles = json.loads(search_help_center(None, "black variants"))["articles"]

    long_text, short_text = articles[0]["text"], articles[1]["text"]
    kept, marker = long_text.rsplit("\n", 1)
    assert marker == TRUNCATED
    assert len(kept) <= MAX_CHARS
    assert long_body.startswith(kept + "\n")
    assert short_text == "Short text."


def test_text_without_line_breaks_is_cut_at_a_space():
    text = "word " * 400
    kept = clip(text).removesuffix(f"\n{TRUNCATED}")
    assert len(kept) <= MAX_CHARS
    assert text.startswith(kept + " ")
