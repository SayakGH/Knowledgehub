from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict



class Settings(BaseSettings):

    chunking_strategy: Literal["fixed", "recursive"] = "recursive"
    chunk_size: int = Field(default=450, gt=0)
    chunk_overlap: int = Field(default=80, ge=0)

    embedding_model: str = "models/gemini-embedding-001"

    collection_name: str = "insurance_knowledge_base"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()