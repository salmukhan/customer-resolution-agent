import json
import os
import random

import psycopg
from openai import OpenAI
from pydantic import BaseModel

from openai_client import openai_client


class Questions(BaseModel):
    questions: list[str]


PROMPT = """You write test questions for a help-center search.
Write {n} short questions a customer of an online store might type, that are answered by the document below.
Use everyday customer words; do not copy phrases from the document.

Document title: {title}
Document:
{body}"""


def ask(client: OpenAI, title: str, body: str, n: int) -> list[str]:
    resp = client.responses.parse(
        model="gpt-4.1-mini",
        input=PROMPT.format(n=n, title=title, body=body),
        text_format=Questions,
    )
    return resp.output_parsed.questions[:n]


if __name__ == "__main__":
    random.seed(42)
    client = openai_client()
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        policy = conn.execute(
            "SELECT title, body FROM documents WHERE kind = 'policy'").fetchall()
        catalog = conn.execute(
            "SELECT title, body FROM documents WHERE kind = 'catalog'").fetchall()

    plan = [(t, b, 3) for t, b in policy] + [(t, b, 1)
                                             for t, b in random.sample(catalog, 10)]

    print("---", plan)
    rows = []
    for title, body, n in plan:
        print(f"---Title----\n{title}\n")
        print(f"---Body----\n{body}\n")
        print(f"---N----\n{n}\n")
        for q in ask(client, title, body, n):
            rows.append({"question": q, "gold_title": title})

    with open("data/rag_questions.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(len(rows))
