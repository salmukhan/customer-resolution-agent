import os

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector

from rag.chunking import build_chunks, load_docs
from rag.embeddings import EMBED_DIM, embed


def main() -> None:
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        register_vector(conn)
        chunks = build_chunks(load_docs(conn))
        vectors = embed([c.content for c in chunks])
        assert len(vectors[0]) == EMBED_DIM

        conn.execute("DELETE FROM chunks")
        rows = [
            (c.document_id, c.strategy, c.chunk_index, c.content, Vector(v))
            for c, v in zip(chunks, vectors, strict=True)
        ]
        conn.cursor().executemany(
            "INSERT INTO chunks (document_id, strategy, chunk_index, content, embedding) "
            "VALUES (%s, %s, %s, %s, %s)",
            rows,
        )
        print(conn.execute("SELECT strategy, count(*) FROM chunks GROUP BY strategy").fetchall())


if __name__ == "__main__":
    main()
