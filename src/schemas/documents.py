from typing import Literal
from pydantic import BaseModel


class IngestionSummary(BaseModel):
    files_processed: int
    pages_loaded: int
    chunks_created: int
    chunks_upserted: int
    total_collection_chunks: int
    chunking_strategy: Literal["fixed", "recursive"]
    chunk_size: int
    chunk_overlap: int
    embedding_model: str
    collection_name: str
    persist_directory: str
    sources_ingested: list[str]