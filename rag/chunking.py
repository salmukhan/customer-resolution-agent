import os
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import psycopg
from psycopg.rows import class_row

Strategy = Literal["doc", "para"]


@dataclass
class Doc:
    id: int
    kind: str
    title: str
    body: str


@dataclass
class Chunk:
    document_id: int
    strategy: Strategy
    chunk_index: int
    content: str


def load_docs(conn) -> list[Doc]:
    with conn.cursor(row_factory=class_row(Doc)) as cur:
        return cur.execute("SELECT id, kind, title, body FROM documents ORDER BY id").fetchall()


def chunk_doc(doc: Doc) -> list[str]:
    return [f"{doc.title}\n\n{doc.body}"]


def chunk_para(doc: Doc, max_chars: int = 500) -> list[str]:
    if doc.kind == "catalog":
        return chunk_doc(doc)
    paragraphs = [p.strip() for p in doc.body.split("\n\n") if p.strip()]
    parts: list[str] = []
    buf = ""
    for p in paragraphs:
        if buf and len(buf) + len(p) > max_chars:
            parts.append(buf)
            buf = ""
        buf = f"{buf}\n\n{p}" if buf else p
    if buf:
        parts.append(buf)
    return [f"{doc.title}\n\n{part}" for part in parts]


STRATEGIES: dict[Strategy, Callable[[Doc], list[str]]] = {"doc": chunk_doc, "para": chunk_para}


def build_chunks(docs: list[Doc]) -> list[Chunk]:
    chunks = []
    for strategy, fn in STRATEGIES.items():
        for doc in docs:
            for i, text in enumerate(fn(doc)):
                chunks.append(
                    Chunk(document_id=doc.id, strategy=strategy, chunk_index=i, content=text)
                )
    return chunks


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        docs = load_docs(conn)
        chunks = build_chunks(docs)

        print(Counter(c.strategy for c in chunks))
        for s in STRATEGIES:
            print(s, "max_len:", max(len(c.content) for c in chunks if c.strategy == s))

        policy_ids = {d.id for d in docs if d.kind == "policy"}
        for c in [c for c in chunks if c.strategy == "para" and c.document_id in policy_ids][:3]:
            print(c.content, "\n---")
