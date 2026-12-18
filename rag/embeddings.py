from config import EMBEDDING_MODEL
from openai_client import openai_client

EMBED_DIM = 1536


def embed(texts: list[str]) -> list[list[float]]:
    response = openai_client().embeddings.create(
        model=EMBEDDING_MODEL,
        input=texts,
        name="embed-texts",
    )
    return [d.embedding for d in response.data]


QUERY_TIMEOUT_S = 3


def embed_query(text: str) -> list[float]:
    """One query at search time: short timeout, no retry, because full-text can answer instead."""
    client = openai_client().with_options(timeout=QUERY_TIMEOUT_S, max_retries=0)
    response = client.embeddings.create(model=EMBEDDING_MODEL, input=[text], name="embed-query")
    return response.data[0].embedding
