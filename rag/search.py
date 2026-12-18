import logging
import os
from collections import defaultdict

import openai
import psycopg
from langfuse import get_client, observe
from pgvector import Vector
from pgvector.psycopg import register_vector

from rag.chunking import Strategy
from rag.embeddings import embed_query

CANDIDATES = 20
FTS_SQL = """
SELECT title
FROM documents,
     to_tsquery('english', replace(plainto_tsquery('english', %(q)s)::text, ' & ', ' | ')) AS query
WHERE tsv @@ query
ORDER BY ts_rank(tsv, query) DESC
LIMIT %(k)s
"""

logger = logging.getLogger(__name__)


def connect() -> psycopg.Connection:
    conn = psycopg.connect(os.environ["DATABASE_URL"])
    register_vector(conn)
    return conn


def nearest_chunks(
    conn, query: str, strategy: Strategy, limit: int = CANDIDATES
) -> list[tuple[str, float]]:
    qvec = embed_query(query)
    return conn.execute(
        """
        SELECT d.title, c.embedding <=> %s AS dist
        FROM chunks c JOIN documents d ON d.id = c.document_id
        WHERE c.strategy = %s
        ORDER BY dist
        LIMIT %s
        """,
        (Vector(qvec), strategy, limit),
    ).fetchall()


def search_vector(conn, query: str, k: int = 5, strategy: Strategy = "doc") -> list[str]:
    titles: list[str] = []
    for title, _ in nearest_chunks(conn, query, strategy, k * 4):
        if title not in titles:
            titles.append(title)
        if len(titles) >= k:
            return titles
    return titles


def search_fulltext(conn, query: str, k: int = 5) -> list[str]:
    return [row[0] for row in conn.execute(FTS_SQL, {"q": query, "k": k}).fetchall()]


def rrf(rankings: list[list[str]], k: int = 60) -> list[str]:
    scores: defaultdict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, title in enumerate(ranking, start=1):
            scores[title] += 1 / (k + rank)
    return sorted(scores, key=scores.get, reverse=True)


@observe(name="retrieve-help-articles", as_type="retriever", capture_input=False)
def search_hybrid(conn, query: str, k: int = 5) -> list[str]:
    get_client().update_current_span(
        input=query, metadata={"k": k, "method": "rrf: vector (para chunks) + full-text"}
    )
    try:
        vector_titles = search_vector(conn, query, 20, strategy="para")
    except openai.APIError:
        logger.warning("Embeddings failed, using full-text only", exc_info=True)
        get_client().update_current_span(level="WARNING", status_message="full-text only")
        vector_titles = []
    fulltext_titles = search_fulltext(conn, query, 20)
    return rrf([vector_titles, fulltext_titles])[:k]


def fetch_bodies(conn, titles: list[str]) -> dict[str, str]:
    """Return {title: body} for the given titles."""
    rows = conn.execute(
        "SELECT title, body FROM documents WHERE title = ANY(%s)",
        (titles,),
    ).fetchall()
    return dict(rows)


if __name__ == "__main__":
    queries = [
        "I want my money back, the shoes don't fit",
        "can I change where my package is going?",
        "do you have wireless headphones in black?",
    ]
    with connect() as conn:
        for query in queries:
            print(f"\n{query}")
            for title, dist in nearest_chunks(conn, query, "doc", 5):
                print(f"  {dist:.3f}  {title}")
            print("  para:", search_vector(conn, query, 5, "para"))
