import os

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector

from rag.embeddings import embed

CANDIDATES = 20

def connect() -> psycopg.Connection:
    conn = psycopg.connect(os.environ["DATABASE_URL"])
    register_vector(conn)
    return conn


def nearest_chunks(conn, query: str, strategy: str, limit: int = CANDIDATES) -> list[tuple[str, float]]:
    qvec = embed([query])[0]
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


def search_vector(conn, query: str, k: int = 5, strategy: str = "doc") -> list[str]:
    titles: list[str] = []
    for (title, _) in nearest_chunks(conn, query, strategy):
        if title not in titles:
            titles.append(title)
        if len(titles) >= k:
            return titles
    return titles


if __name__ == "__main__":
    queries = [
        "I want my money back, the shoes don't fit",
        "can I change where my package is going?", 
        "do you have wireless headphones in black?",
    ]
    with connect() as conn:
        for q in queries:
            print(f"\n{q}")
            for title, dist in nearest_chunks(conn, q, "doc", 5):
                print(f"  {dist:.3f}  {title}")
            print("  para:", search_vector(conn, q, 5, "para"))