import hashlib
import json
from pathlib import Path
from typing import Literal

from langchain_core.documents import Document

from langchain_community.document_loaders import PyPDFLoader

from langchain_text_splitters import (
    CharacterTextSplitter,
    RecursiveCharacterTextSplitter
)


def get_chunk_id(
    source: str,
    filename: str,
    page: int | None,
    index: int,
    text: str
) -> str:

    value = f"{source}|{filename}|{page}|{index}|{text}"

    return "chk_" + hashlib.sha256(
        value.encode()
    ).hexdigest()[:24]


class DocumentIngestionService:

    def __init__(
        self,
        chunking_strategy: Literal[
            "fixed", "recursive"
        ] = "recursive",
        chunk_size: int = 450,
        chunk_overlap: int = 80
    ):

        if (
            chunk_size <= 0
            or not 0 <= chunk_overlap < chunk_size
        ):
            raise ValueError(
                "Invalid chunk size or overlap"
            )

        self.strategy = chunking_strategy
        self.size = chunk_size
        self.overlap = chunk_overlap

        if chunking_strategy == "fixed":

            self._splitter = CharacterTextSplitter(
                separator="",
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap
            )

        elif chunking_strategy == "recursive":

            self._splitter = RecursiveCharacterTextSplitter(
                separators=["\n\n", "\n", ". ", " ", ""],
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap
            )

        else:

            raise ValueError(
                f"Unknown chunking strategy: {chunking_strategy}"
            )

    def load_directory(
        self,
        directory: Path | str,
        metadata_path: Path | str | None = None
    ) -> list[Document]:

        root = Path(directory).resolve()

        manifest = (
            Path(metadata_path)
            if metadata_path
            else root / "document_metadata.json"
        )

        records = json.loads(
            manifest.read_text(encoding="utf-8")
        )

        documents = []
        seen = set()

        for record in records:

            document_id = record["document_id"]

            if document_id in seen:
                raise ValueError(
                    f"Duplicate document ID: {document_id}"
                )

            seen.add(document_id)

            # Resolve the actual PDF path

            relative = Path(record["file_pdf"])

            # Replace the old rag_documents directory

            if (
                relative.parts
                and relative.parts[0] == "rag_documents"
            ):
                relative = Path(*relative.parts[1:])

            path = (root / relative).resolve()

            if (
                not path.is_relative_to(root)
                or not path.is_file()
            ):
                raise FileNotFoundError(
                    f"Invalid or missing PDF: {path}"
                )

            # Extract metadata compatible with ChromaDB

            metadata = {
                key: value
                for key, value in record.items()
                if key not in (
                    "file_pdf",
                    "file_txt_mirror"
                )
                and isinstance(
                    value, (str, int, float, bool)
                )
            }

            # Load PDF page by page

            loader = PyPDFLoader(str(path))

            loaded_pages = loader.load()

            usable_pages = [
                page
                for page in loaded_pages
                if page.page_content.strip()
            ]

            if not usable_pages:
                raise ValueError(
                    f"No extractable text: {path}"
                )

            # Attach metadata to each page

            for page in usable_pages:

                page.metadata = {
                    **{
                        key: value
                        for key, value in page.metadata.items()
                        if isinstance(
                            value, (str, int, float, bool)
                        )
                    },

                    **metadata,

                    "source": relative.as_posix(),
                    "filename": path.name
                }

                documents.append(page)

        return documents

    def chunk_documents(
        self,
        documents: list[Document]
    ) -> list[Document]:

        chunks = []

        for document in documents:

            split_documents = (
                self._splitter.split_documents(
                    [document]
                )
            )

            for index, chunk in enumerate(
                split_documents
            ):

                metadata = chunk.metadata

                chunk_id = get_chunk_id(
                    source=metadata["source"],
                    filename=metadata["filename"],
                    page=metadata.get("page"),
                    index=index,
                    text=chunk.page_content
                )

                metadata.update(
                    chunk_id=chunk_id,
                    chunk_index=index,
                    chunking_strategy=self.strategy
                )

                chunk.id = chunk_id

                chunks.append(chunk)

        return chunks