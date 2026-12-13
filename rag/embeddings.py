from openai_client import openai_client

EMBED_MODEL = "text-embedding-3-small"
EMBED_DIM = 1536


def embed(texts: list[str]) -> list[list[float]]:
    response = openai_client().embeddings.create(
        model=EMBED_MODEL,
        input=texts,
        name="embed-texts",
    )
    return [d.embedding for d in response.data]
