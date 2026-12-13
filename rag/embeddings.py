from functools import cache

from langfuse.openai import OpenAI

EMBED_MODEL = "text-embedding-3-small"
EMBED_DIM = 1536


@cache
def _client() -> OpenAI:
    return OpenAI()


def embed(texts: list[str]) -> list[list[float]]:
    response = _client().embeddings.create(
        model=EMBED_MODEL,
        input=texts,
        name="embed-texts",
    )
    return [d.embedding for d in response.data]
