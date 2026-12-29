"""
API routes for RAG operations.
"""

import logging
from typing import Annotated

from fastapi import APIRouter, File, Form, Header, HTTPException, UploadFile
from langchain_core.messages import AIMessage, HumanMessage
from starlette.concurrency import run_in_threadpool

from src.memory.chat_history_mongo import ChatHistory
from src.models.query_request import QueryRequest
from src.models.state import State
from src.rag.document_upload import documents
from src.rag.graph_builder import builder
from src.tools.common_tools import extract_text_content

logger = logging.getLogger(__name__)
router = APIRouter()

PROVIDER_MODELS = {
    "gemini": ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-2.5-pro"],
    "freellmapi": ["nemotron-3.5-lightning","deepseek-v4.1-flash-1017","qwen3.6-27b","thedrummer-behemoth-128b-v3-q4-k-m","auto:default"],
    "openrouter": [
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "openai/gpt-oss-20b:free",
    ],
} 


@router.get("/rag/providers")
async def rag_providers():
    """Return providers and models available for chat selection."""
    return {
        "providers": [
            {"id": provider, "models": models}
            for provider, models in PROVIDER_MODELS.items()
        ]
    }


@router.get("/v1/models")
async def openai_models():
    """Return the model catalog in OpenAI-compatible format."""
    data = [
        {"id": model, "object": "model", "owned_by": provider}
        for provider, models in PROVIDER_MODELS.items()
        for model in models
    ]
    return {"object": "list", "data": data}


@router.get("/rag/history/{session_id}")
async def rag_history(session_id: str):
    """Return stored messages for a chat session."""
    history = ChatHistory.get_session_history(session_id)
    messages = await history.get_messages()
    return {
        "messages": [
            {
                "role": "assistant" if message.type == "ai" else "user",
                "content": extract_text_content(message.content),
            }
            for message in messages
        ]
    }


@router.post("/rag/query")
async def rag_query(req: QueryRequest):
    """
    Process a RAG query and return the result.

    Args:
        req: The query request containing query text and session_id.

    Returns:
        The generated response from the RAG pipeline.
    """
    provider = (req.provider or "gemini").strip().lower()
    model = (req.model or "").strip()

    if provider not in PROVIDER_MODELS:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")
    if model and model not in PROVIDER_MODELS[provider]:
        raise HTTPException(
            status_code=400,
            detail=f"Model '{model}' is not available for provider '{provider}'",
        )

    if not model:
        model = PROVIDER_MODELS[provider][0]

    logger.info("RAG request using provider=%s model=%s session=%s", provider, model, req.session_id)

    chat_history = ChatHistory.get_session_history(req.session_id)
    try:
        await chat_history.add_message(HumanMessage(content=req.query))

        # Fetch full history
        messages = await chat_history.get_messages()
        initial_state: State = {
            "messages": messages,
            "binary_score": None,
            "route": None,
            "latest_query": None,
            "rewrite_count": 0,
            "provider": provider,
            "model": model,
        }
        result = await builder.ainvoke(initial_state)
        output_text = extract_text_content(result["messages"][-1].content)

        # Save assistant message
        await chat_history.add_message(AIMessage(content=output_text))
    except Exception:
        logger.exception("RAG query failed for session %s", req.session_id)
        raise HTTPException(
            status_code=500,
            detail="Failed to process the RAG query",
        ) from None

    return {"result": {"content": output_text}}


@router.post("/rag/documents/upload")
async def upload_file(
    file: Annotated[UploadFile, File()],
    description: Annotated[str | None, Form()] = None,
    x_description: Annotated[str | None, Header(alias="X-Description")] = None,
):
    """
    Upload a document for RAG processing.

    The description can be sent as a form field (supports Unicode text) or via
    the X-Description header for API compatibility.

    Args:
        file: The file to upload (PDF or TXT).
        description: Document description provided as a form field.
        x_description: Document description provided as a header.

    Returns:
        Upload status.
    """
    doc_description = (description or x_description or "").strip()
    if not doc_description:
        raise HTTPException(
            status_code=400,
            detail="A document description is required (form field or X-Description header)",
        )

    status_upload = await run_in_threadpool(documents, doc_description, file)
    if not status_upload:
        raise HTTPException(
            status_code=500,
            detail="Document processing or indexing failed. Check the backend logs for details.",
        )
    return {"status": status_upload}
