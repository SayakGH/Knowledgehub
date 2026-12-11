from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env")

from src.core.config import get_settings

from src.infra.vector_store import (
    get_vector_store,
    CHROMA_DIR
)

from src.services.ingestion import (
    DocumentIngestionService
)

from src.schemas.documents import IngestionSummary


def main():

    settings = get_settings()

    input_dir = PROJECT_ROOT / "data" / "docs"

    # Initialize ingestion service

    ingestion = DocumentIngestionService(
        chunking_strategy=settings.chunking_strategy,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap
    )

    # Load documents with metadata

    documents = ingestion.load_directory(
        input_dir
    )

    if not documents:
        print("No documents found.")
        return

    print(f"Loaded {len(documents)} document pages.")

    # Create chunks

    chunks = ingestion.chunk_documents(documents)

    if not chunks:
        print("No chunks created.")
        return

    print(f"Created {len(chunks)} chunks.")

    # Initialize vector store

    store = get_vector_store()

    # Extract deterministic chunk IDs

    chunk_ids = [
        chunk.metadata["chunk_id"]
        for chunk in chunks
    ]

    # Generate embeddings and upsert documents

    print("Generating embeddings and storing chunks...")

    inserted_ids = store.add_documents(
        documents=chunks,
        ids=chunk_ids
    )

    upserted = len(inserted_ids)

    # Count total chunks in the collection

    total_collection_chunks = len(
        store.get(include=[])["ids"]
    )

    # Count unique documents

    processed = len({
        doc.metadata["document_id"]
        for doc in documents
    })

    # Generate ingestion summary

    summary = IngestionSummary(
        files_processed=processed,
        pages_loaded=len(documents),
        chunks_created=len(chunks),
        chunks_upserted=upserted,
        total_collection_chunks=total_collection_chunks,

        chunking_strategy=settings.chunking_strategy,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,

        embedding_model=settings.embedding_model,
        collection_name=settings.collection_name,

        persist_directory=str(CHROMA_DIR),

        sources_ingested=[
            str(input_dir)
        ]
    )

    print("\nIngestion completed successfully.\n")

    print(summary.model_dump_json(indent=2))


if __name__ == "__main__":
    main()