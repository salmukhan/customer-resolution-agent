"""Do help-center answers cite real articles? One agent turn per RAG question."""

import json
import re
from pathlib import Path

from langfuse import get_client

from agent.approval import AutoApprove
from agent.gate import Session
from agent.loop import agent_turn
from openai_client import openai_client
from retail.db import load_db

QUESTIONS_PATH = Path(__file__).resolve().parents[1] / "data" / "rag_questions.jsonl"
N_QUESTIONS = 10
CITATION = re.compile(r"\[([^\]]+)\]")


def retrieved_titles(messages: list[dict]) -> set[str]:
    """Titles returned by every search_help_center call in this turn."""
    search_ids = {
        call["id"]
        for m in messages
        if m["role"] == "assistant"
        for call in m.get("tool_calls", [])
        if call["function"]["name"] == "search_help_center"
    }
    titles = set()
    for m in messages:
        if m["role"] != "tool" or m["tool_call_id"] not in search_ids:
            continue
        try:
            articles = json.loads(m["content"])["articles"]
        except (json.JSONDecodeError, KeyError):
            continue
        titles.update(article["title"] for article in articles)
    return titles


def check(client, db, question: dict) -> dict:
    messages = [{"role": "user", "content": question["question"]}]
    reply = agent_turn(
        client,
        messages,
        db,
        {"input": 0, "output": 0, "cached": 0, "cache_write": 0},
        Session(),
        AutoApprove(),
    )
    retrieved = retrieved_titles(messages)
    cited = set(CITATION.findall(reply))
    return {
        "searched": bool(retrieved),
        "cited": bool(cited),
        "valid": bool(cited) and cited <= retrieved,
        "gold_cited": question["gold_title"] in cited,
        "reply": reply,
    }


CHECKS = ["searched", "cited", "valid", "gold_cited"]


def main() -> None:
    client, db = openai_client(), load_db()
    lines = QUESTIONS_PATH.read_text().splitlines()[:N_QUESTIONS]
    questions = [json.loads(line) for line in lines]
    results = [check(client, db, q) for q in questions]

    for q, r in zip(questions, results, strict=True):
        marks = " ".join("✓" if r[c] else "✗" for c in CHECKS)
        print(f"{marks}  {q['question']}")
    print(" · ".join(f"{c} {sum(r[c] for r in results)}/{len(results)}" for c in CHECKS))

    print("\n--- replies without a citation ---")
    for q, r in zip(questions, results, strict=True):
        if not r["cited"]:
            print(f"\nQ: {q['question']}\nA: {r['reply'][:300]}")
    get_client().flush()


if __name__ == "__main__":
    main()
