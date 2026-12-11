import logging
from time import monotonic

from langchain_core.documents import Document

from src.infra.vector_store import get_vector_store

logger = logging.getLogger("uvicorn.error")


class SyncRetrievalService:

    def __init__(self):
        logger.info("Assessment retrieval: opening Chroma vector store")
        self.vector_store = get_vector_store()
        logger.info("Assessment retrieval: Chroma vector store ready")

    def retrieve(
        self,
        query: str,
        top_k: int = 5
    ) -> list[Document]:

        started = monotonic()
        logger.info("Assessment retrieval: starting embedding and similarity search")
        try:
            documents = self.vector_store.similarity_search(
                query=query,
                k=top_k
            )
        except Exception:
            logger.exception("Assessment retrieval failed after %.1fs", monotonic() - started)
            raise
        logger.info("Assessment retrieval: found %d documents in %.1fs", len(documents), monotonic() - started)

        return documents


class RetrievalService:

    def __init__(self):
        self.vector_store = get_vector_store()

    async def retrieve(
        self,
        query: str,
        top_k: int = 5
    ) -> list[Document]:

        documents = await self.vector_store.asimilarity_search(
            query=query,
            k=top_k
        )

        return documents
