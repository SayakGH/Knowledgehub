from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env")

from src.services.rag import RAGService


def main():

    rag = RAGService()

    while True:

        question = input("\nQuestion: ").strip()

        if question.lower() in ["exit", "quit"]:
            break

        if not question:
            continue

        response = rag.query(
            question=question,
            top_k=5
        )

        print("\nAnswer:")
        print(response["answer"])

        print("\nSources:")

        for source in response["sources"]:

            print(
                source["metadata"].get("document_id"),
                source["metadata"].get("title")
            )


if __name__ == "__main__":
    main()