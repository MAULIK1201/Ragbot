"""
Retriever setup and vector store configuration.
"""

import logging
import threading
from pathlib import Path

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.tools import create_retriever_tool

from src.core.config import PROJECT_ROOT, settings

logger = logging.getLogger(__name__)

DESCRIPTION_FILE = PROJECT_ROOT / "description.txt"
DEFAULT_DESCRIPTION = "the uploaded document(s)"


class GeminiEmbeddings(Embeddings):
    """Embeddings adapter using Google's native Gemini SDK."""

    def __init__(self, api_key: str, model: str):
        from google import genai

        self.model = model
        self._client = genai.Client(api_key=api_key)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        response = self._client.models.embed_content(model=self.model, contents=texts)
        return [item.values for item in response.embeddings]

    def embed_query(self, text: str) -> list[float]:
        response = self._client.models.embed_content(model=self.model, contents=[text])
        return response.embeddings[0].values


def create_embeddings():
    """Create the configured embedding provider."""
    provider = settings.EMBEDDING_PROVIDER

    if provider == "gemini":
        if not settings.GEMINI_API_KEY:
            raise RuntimeError("GEMINI_API_KEY is required when EMBEDDING_PROVIDER=gemini")
        return GeminiEmbeddings(
            api_key=settings.GEMINI_API_KEY,
            model=settings.GEMINI_EMBEDDING_MODEL,
        )

    if provider == "voyage":
        from langchain_voyageai import VoyageAIEmbeddings

        return VoyageAIEmbeddings(
            voyage_api_key=settings.VOYAGEAI_API_KEY,
            model=settings.VOYAGEAI_MODEL,
        )

    raise ValueError(
        f"Unsupported EMBEDDING_PROVIDER '{provider}'. Use gemini or voyage."
    )


embeddings = create_embeddings()
# Backward-compatible name used by existing tests and imports.
voyage_embeddings = embeddings

_faiss_vectorstore = None
_lock = threading.RLock()


def _load_description() -> str:
    try:
        description = DESCRIPTION_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return DEFAULT_DESCRIPTION
    return description or DEFAULT_DESCRIPTION


def retriever_chain(chunks: list[Document]):
    global _faiss_vectorstore

    try:
        with _lock:
            vectorstore = FAISS.from_documents(documents=chunks, embedding=embeddings)
            _faiss_vectorstore = vectorstore
        logger.info("FAISS vector store initialized with %s document chunks", len(chunks))
        return True
    except Exception:
        logger.exception("Error storing documents in FAISS")
        return False


def get_retriever():
    try:
        with _lock:
            if _faiss_vectorstore is not None:
                retriever = _faiss_vectorstore.as_retriever()
            else:
                dummy_doc = Document(
                    page_content="No documents have been uploaded yet. Please upload a document first.",
                    metadata={"source": "initialization"},
                )
                retriever = FAISS.from_documents(
                    documents=[dummy_doc], embedding=embeddings
                ).as_retriever()

        description = _load_description()
        return create_retriever_tool(
            retriever,
            "retriever_customer_uploaded_documents",
            f"Use this tool **only** to answer questions about: {description}\n"
            "Don't use this tool to answer anything else.",
        )
    except Exception as exc:
        logger.exception("Error initializing retriever")
        raise Exception(exc) from exc
