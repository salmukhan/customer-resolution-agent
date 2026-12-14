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
