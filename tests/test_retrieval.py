from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env")

from src.services.retriever import SyncRetrievalService


def main():

    retriever = SyncRetrievalService()

    query = input("Enter your query: ")

    documents = retriever.retrieve(
        query=query,
        top_k=5
    )
    print(f"\nRetrieved {len(documents)} documents for query: '{query}'")

    for index, doc in enumerate(documents, start=1):

        print(f"\nResult {index}")
        print("-" * 60)

        print(doc.page_content)

        print("\nMetadata:")
        print(doc.metadata)


if __name__ == "__main__":
    main()