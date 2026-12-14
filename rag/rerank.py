from pydantic import BaseModel

from config import RERANK_MODEL
from openai_client import openai_client
from rag.search import search_hybrid

RERANK_MODEL = RERANK_MODEL
CANDIDATES = 10
MAX_CHARS = 1000

INSTRUCTIONS = """You rank help-center documents for a customer support agent.
Order the candidates by how well they answer the customer's question.
Return every candidate number exactly once, most relevant first."""


class Ranking(BaseModel):
    ids: list[int]  # candidate numbers, most relevant first


def rerank(conn, query: str, titles: list[str], k: int = 5) -> list[str]:
    bodies = dict(
        conn.execute(
            "SELECT title, body FROM documents WHERE title = ANY(%s)", (titles,)
        ).fetchall()
    )
    candidates = "\n\n".join(
        f"[{i}] {t}\n{bodies[t][:MAX_CHARS]}" for i, t in enumerate(titles, start=1)
    )
    response = openai_client().responses.parse(
        model=RERANK_MODEL,
        instructions=INSTRUCTIONS,
        input=f"Question: {query}\n\nCandidates:\n{candidates}",
        text_format=Ranking,
        temperature=0,
        name="rerank-documents",
    )
    if response.output_parsed is None:
        return titles[:k]
    ids = [i for i in response.output_parsed.ids if 1 <= i <= len(titles)]
    ranked = list(dict.fromkeys(titles[i - 1] for i in ids))
    ranked += [t for t in titles if t not in ranked]
    return ranked[:k]


def search_hybrid_rerank(conn, query: str, k: int = 5) -> list[str]:
    candidates = search_hybrid(conn, query, CANDIDATES)
    return rerank(conn, query, candidates, k)
