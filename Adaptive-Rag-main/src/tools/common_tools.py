"""
Common tools for document and description processing.
"""

import logging

from src.llms.litellm import llm_freeapi

logger = logging.getLogger(__name__)


def extract_text_content(content) -> str:
    """Extract plain text from a string or structured LangChain message content."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "\n".join(p.strip() for p in parts if p.strip()).strip()
    return str(content).strip()


def enhance_description_with_llm(user_description: str) -> str:
    """
    Enhance user-provided document description using LLM.

    Rewrites the description to be suitable as a retriever tool instruction
    that clearly indicates the tool is only for answering questions about
    the uploaded content.

    Args:
        user_description: The original user-provided description.

    Returns:
        Enhanced description formatted as a tool instruction.
    """
    prompt = f"""
    Rewrite the following user-provided document description to be used as a retriever tool instruction.
    It should clearly state that the tool is only for answering questions about the uploaded content.

    Description: "{user_description}"

    Tool Instruction:"""

    try:
        response = llm_freeapi.invoke(prompt)
    except Exception:
        logger.exception("Could not enhance document description with LLM")
        return user_description.strip()

    enhanced = extract_text_content(response.content)
    return enhanced or user_description.strip()