"""Send buffered Langfuse traces when the API shuts down."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from langfuse import get_client as get_langfuse


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    get_langfuse().shutdown()
