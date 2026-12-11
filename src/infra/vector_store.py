"""Persistent Chroma vector store used for document retrieval."""

from functools import lru_cache
from pathlib import Path

from langchain_chroma import Chroma

from src.infra.embeddings import get_embeddings

PROJECT_DIR = Path(__file__).resolve().parents[2]
CHROMA_DIR = PROJECT_DIR / "data" / "chroma"
COLLECTION_NAME = "knowledgehub"


@lru_cache(maxsize=1)
def get_vector_store() -> Chroma:
    """Open the persistent project-local Chroma collection."""
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=get_embeddings(),
        persist_directory=str(CHROMA_DIR),
    )
