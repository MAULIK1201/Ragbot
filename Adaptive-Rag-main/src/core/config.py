"""
Core configuration and environment settings.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


def normalize_openai_model(model: str) -> str:
    """Ensure LiteLLM receives an OpenAI-qualified model name for custom base URLs."""
    if not model or model.startswith("openai/"):
        return model
    return f"openai/{model}"




class Settings:
    """Application settings loaded from environment variables."""

    # Provider selection: gemini, freelLM, openrouter, or voyage
    LLM_PROVIDER: str = os.getenv("freellmapi", "gemini").strip().lower()
    EMBEDDING_PROVIDER: str = os.getenv("EMBEDDING_PROVIDER", "gemini").strip().lower()

    # Google Gemini (Google AI Studio)
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    
    GEMINI_EMBEDDING_MODEL: str = os.getenv(
        "GEMINI_EMBEDDING_MODEL", "gemini-embedding-2"
    )
    
    

    VOYAGEAI_API_KEY: str = os.getenv("VOYAGEAI_API_KEY", "")
    VOYAGEAI_MODEL: str = os.getenv("VOYAGEAI_MODEL", "voyage-3")
    FREELLMAPI_KEY: str = os.getenv("FREELLMAPI_KEY","")
    FREELLMAPI_MODEL: str = normalize_openai_model(
        os.getenv("FREELLMAPI_MODEL", "nemotron-3.5-lightning")
    )
    FREELLMAPI_BASE_URL: str = os.getenv("FREELLMAPI_BASE_URL", "http://127.0.0.1:31415")
    OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")
    OPENROUTER_MODEL: str = os.getenv(
        "OPENROUTER_MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free"
    )
    TAVILY_API_KEY: str = os.getenv("TAVILY_API_KEY", "")
    QDRANT_URL = os.getenv("QDRANT_URL")
    QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
    CODE_COLLECTION = os.getenv("QDRANT_CODE_COLLECTION", "codebase")
    DOCS_COLLECTION = os.getenv("QDRANT_DOCS_COLLECTION", "guidelines")


settings = Settings()

os.environ["TAVILY_API_KEY"] = settings.TAVILY_API_KEY


