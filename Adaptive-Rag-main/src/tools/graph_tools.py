"""
Tools for graph routing and document grading.
"""

import logging
from typing import Literal

from langchain_core.prompts import PromptTemplate
from langgraph.constants import END

from src.config.settings import Config
from src.llms.litellm import llm_freeapi
from src.models.state import State
from src.models.verification_result import VerificationResult
from src.tools.common_tools import extract_text_content

logger = logging.getLogger(__name__)
config = Config()

MAX_REWRITES = 2


def routing_tool(state: State) -> Literal["retriever", "general_llm", "web_search", "history_llm"]:
    """
    Route the graph to the appropriate node based on query classification.

    Args:
        state (State): The current state of the graph.

    Returns:
        The next node to execute: "retriever", "general_llm", or "web_search".
    """
    route = state.get("route")
    if route == "history":
        return "history_llm"
    if route == "index":
        return "retriever"
    if route == "search":
        return "web_search"
    return "general_llm"


def doc_tool(state: State) -> Literal["rewrite", "generate", "web_search"]:
    """
    Determine whether the retrieved context needs another retrieval pass.

    Rewriting is bounded so an unhelpful grader cannot cause an infinite loop.

    Args:
        state (State): The current state of the graph.

    Returns:
        "generate" if the context is relevant, "rewrite" for another pass, or
        "web_search" once the rewrite budget is exhausted.
    """
    score = state.get("binary_score")
    logger.debug("[doc_tool] Routing based on score: %s", score)
    if score == "yes":
        return "generate"
    if (state.get("rewrite_count") or 0) >= MAX_REWRITES:
        logger.info("Rewrite limit reached; falling back to web search")
        return "web_search"
    return "rewrite"


def verify_answer(state: State) -> Literal["__end__", "generate"]:
    """
    Verify whether the final answer is faithful to the retrieved context.

    Args:
        state (State): The current state of the graph.

    Returns:
        "__end__" if answer is faithful, otherwise "generate" to retry.
    """
    if state.get("route") == "general":
        return END

    messages = state["messages"]
    if len(messages) < 2:
        return END

    # The last message is the generated answer; the preceding message holds
    # the retrieved context that was passed to the generator.
    context = extract_text_content(messages[-2].content)
    final_answer = extract_text_content(messages[-1].content)

    verify_prompt = PromptTemplate(
        template=config.prompt("verify_prompt"),
        input_variables=["question", "context", "final_answer"]
    )
    llm_with_verification = llm_freeapi.with_structured_output(VerificationResult)

    verify_chain = verify_prompt | llm_with_verification

    result = verify_chain.invoke({
        "question": state.get("latest_query", ""),
        "context": context,
        "final_answer": final_answer
    })

    if result.faithful:
        return END
    logger.info("Generating again as answer is not faithful.")
    return "generate"
