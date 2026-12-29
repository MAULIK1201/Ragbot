"""Google ADK ReAct agent for document retrieval and question answering."""

from typing import Any

from google.adk.agents import Agent
from google.adk.agents.run_config import RunConfig
from google.adk.models.lite_llm import LiteLlm
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from src.config.settings import Config
from src.core.config import settings
from src.llms.litellm import _qualify_gemini_model

APP_NAME = "adaptive_rag"
USER_ID = "rag_user"
MAX_LLM_CALLS = 3  # Two retrieval passes plus the final answer.


def search_uploaded_documents(query: str) -> dict[str, Any]:
    """Search the uploaded-document index for information relevant to query."""
    from src.rag.retriever_setup import get_retriever

    retriever_tool = get_retriever()
    return {"results": retriever_tool.invoke({"query": query})}


def _create_adk_model():
    """Create the ADK model using the same provider selection as the graph."""
    if settings.LLM_PROVIDER == "gemini":
        if not settings.GEMINI_API_KEY:
            raise RuntimeError("GEMINI_API_KEY is required when LLM_PROVIDER=gemini")
        return LiteLlm(
            model=_qualify_gemini_model(settings.GEMINI_MODEL),
            api_key=settings.GEMINI_API_KEY,
        )
    if settings.LLM_PROVIDER in ("freellmapi", "freellm"):
        return LiteLlm(
            model=settings.FREELLMAPI_MODEL,
            api_key=settings.FREELLMAPI_KEY,
            api_base=settings.FREELLMAPI_BASE_URL,
        )
    if settings.LLM_PROVIDER == "openrouter":
        model = settings.OPENROUTER_MODEL
        if not model.startswith("openrouter/"):
            model = f"openrouter/{model}"
        return LiteLlm(
            model=model,
            api_key=settings.OPENROUTER_API_KEY,
            api_base="https://openrouter.ai/api/v1",
        )
    raise ValueError(f"Unsupported LLM_PROVIDER '{settings.LLM_PROVIDER}'")


react_agent = Agent(
    name="document_retriever_agent",
    model=_create_adk_model(),
    description="Answers questions using the user's uploaded documents.",
    instruction=Config().prompt("system_prompt"),
    tools=[search_uploaded_documents],
)


async def run_retriever_agent(
    query: str,
) -> tuple[str, list[dict[str, Any]]]:
    """Run the ADK agent for one query and return its answer and tool calls."""
    session_service = InMemorySessionService()
    runner = Runner(
        agent=react_agent,
        app_name=APP_NAME,
        session_service=session_service,
    )
    session = await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
    )
    message = types.Content(
        role="user",
        parts=[types.Part(text=query)],
    )

    final_answer = None
    tool_calls: list[dict[str, Any]] = []
    async for event in runner.run_async(
        user_id=USER_ID,
        session_id=session.id,
        new_message=message,
        run_config=RunConfig(max_llm_calls=MAX_LLM_CALLS),
    ):
        parts = event.content.parts if event.content else None
        for part in parts or []:
            if part.function_call:
                tool_calls.append({
                    "tool": part.function_call.name,
                    "input": part.function_call.args or {},
                })

        if event.is_final_response():
            parts = event.content.parts if event.content else None
            final_answer = "".join(
                part.text for part in parts or [] if part.text
            )

    if not final_answer:
        raise RuntimeError("The ADK retrieval agent returned no final answer.")

    return final_answer, tool_calls
