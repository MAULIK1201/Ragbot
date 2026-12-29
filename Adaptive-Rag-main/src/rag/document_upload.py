"""
Document upload and processing module.
"""

import logging
import os
import tempfile

from fastapi import File, HTTPException, UploadFile
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.rag.retriever_setup import DESCRIPTION_FILE, _lock, retriever_chain
from src.tools.common_tools import enhance_description_with_llm

logger = logging.getLogger(__name__)


def documents(description: str, file: UploadFile = File(...)) -> bool:
    """
    Process and upload a document for RAG.

    Validates file type, loads content, enhances description, chunks documents,
    and stores them in the vector database.

    Args:
        description: User-provided document description.
        file: The uploaded file (PDF or TXT).

    Returns:
        Boolean indicating success of the upload process.

    Raises:
        HTTPException: If file type is not supported or loading fails.
    """
    with _lock:
        filename = file.filename
        if not filename:
            raise HTTPException(
                status_code=400,
                detail="An uploaded file must have a filename",
            )

        suffix = os.path.splitext(filename)[1].lower()
        if suffix not in (".pdf", ".txt"):
            raise HTTPException(
                status_code=400,
                detail="Only PDF and TXT files are supported",
            )

        file.file.seek(0)
        file_bytes = file.file.read()

        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                delete=False,
                suffix=suffix
            ) as tmp_file:
                tmp_path = tmp_file.name
                tmp_file.write(file_bytes)

            if suffix == ".pdf":
                loader = PyPDFLoader(tmp_path)
            else:
                loader = TextLoader(
                    tmp_path,
                    encoding="utf-8",
                    autodetect_encoding=True,
                )
            docs = loader.load()
        except Exception as exc:
            logger.exception("Error loading uploaded file %s", filename)
            raise HTTPException(
                status_code=500,
                detail=f"Error loading file: {exc}",
            ) from exc
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)

        if not docs:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file contains no readable text",
            )

        description_llm = enhance_description_with_llm(description)

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=150
        )
        chunks = splitter.split_documents(docs)

        if not chunks:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file contains no text to index",
            )

        if not retriever_chain(chunks):
            return False

        # Only persist the description once the index was updated successfully.
        try:
            DESCRIPTION_FILE.write_text(description_llm, encoding="utf-8")
        except OSError:
            logger.exception("Could not persist document description")

        return True
