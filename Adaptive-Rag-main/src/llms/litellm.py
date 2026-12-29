"""Extensible chat-model configuration for the RAG application."""

from langchain_litellm import ChatLiteLLM

from src.core.config import normalize_openai_model, settings


def _qualify_gemini_model(model: str) -> str:
    """Ensure LiteLLM routes Gemini models through Google AI Studio."""
    if not model:
        return "gemini/gemini-3.8-flash"
    return model if model.startswith(("gemini/", "vertex_ai/")) else f"gemini/{model}"


def create_chat_model(provider: str | None = None, model: str | None = None):
    """Create a chat model for the configured or request-selected provider."""
    provider = (provider or settings.LLM_PROVIDER).strip().lower()

    if provider == "gemini":
        if not settings.GEMINI_API_KEY:
            raise RuntimeError("GEMINI_API_KEY is required when provider=gemini")
        selected_model = model or settings.GEMINI_MODEL
        return ChatLiteLLM(
            model=_qualify_gemini_model(selected_model),
            api_key=settings.GEMINI_API_KEY,
        )

    if provider in ("freellmapi", "freellm"):
        return ChatLiteLLM(
            model=normalize_openai_model(model or settings.FREELLMAPI_MODEL),
            api_key=settings.FREELLMAPI_KEY,
            api_base=settings.FREELLMAPI_BASE_URL,
        )

    if provider == "openrouter":
        selected_model = model or settings.OPENROUTER_MODEL
        if not selected_model.startswith("openrouter/"):
            selected_model = f"openrouter/{selected_model}"
        return ChatLiteLLM(
            model=selected_model,
            api_key=settings.OPENROUTER_API_KEY,
            api_base="https://openrouter.ai/api/v1",
        )

    raise ValueError(
        f"Unsupported LLM_PROVIDER '{provider}'. "
        "Use gemini, freellmapi, or openrouter."
    )


llm_chat = create_chat_model()
# Backward-compatible name used throughout the graph.
llm_freeapi = llm_chat
