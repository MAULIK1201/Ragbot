"""
Graph builder module for the adaptive RAG system.
"""

import logging

from langchain_community.tools import TavilySearchResults
from langchain_core.messages import AIMessage
from langchain_core.prompts import PromptTemplate
from langgraph.constants import START, END
from langgraph.graph.state import StateGraph

from src.rag.reAct_agent import run_retriever_agent
from src.rag.retriever_setup import get_retriever
from src.config.settings import Config
from src.llms.litellm import create_chat_model
from src.models.grade import Grade
from src.models.route_identifier import RouteIdentifier
from src.models.state import State
from src.tools.common_tools import extract_text_content
from src.tools.graph_tools import routing_tool, doc_tool

logger = logging.getLogger(__name__)
config = Config()


def get_request_llm(state: State):
    """Create the chat model selected for this RAG request."""
    return create_chat_model(state.get("provider"), state.get("model"))


# Node implementations
def query_classifier(state: State):
    """
    Classify the query to determine if it's related to indexed documents.

    Args:
        state (State): The current state of the graph.

    Returns:
        dict: Updated state with route and latest_query.
    """
    question = extract_text_content(state["messages"][-1].content)
    retriever = get_retriever()
    context = retriever.invoke({"query": question})
    logger.debug("Retrieved classification context: %s", context)

    recent_history = "\n".join(
        f"{'User' if message.type == 'human' else 'Assistant'}: "
        f"{extract_text_content(message.content)[:300]}"
        for message in state["messages"][-5:-1]
    ) or "(No previous messages)"

    llm_with_structured_output = get_request_llm(state).with_structured_output(RouteIdentifier)
    classify_prompt = PromptTemplate(
        template=config.prompt("classify_prompt"),
        input_variables=["question", "context", "chat_history"]
    )
    chain = classify_prompt | llm_with_structured_output
    result = chain.invoke({
        "question": question,
        "context": context,
        "chat_history": recent_history,
    })
    logger.debug("Query classified as: %s", result.route)

    return {
        "messages": state["messages"],
        "route": result.route,
        "latest_query": question,
        "rewrite_count": 0,
    }


def history_llm(state: State):
    """Answer questions about previous messages using only stored chat history."""
    question = extract_text_content(state["messages"][-1].content)
    prior_messages = state["messages"][:-1]
    chat_history_text = "\n".join(
        f"{'User' if message.type == 'human' else 'Assistant'}: {extract_text_content(message.content)}"
        for message in prior_messages
    ) or "(No previous messages)"

    history_prompt = PromptTemplate(
        template=config.prompt("history_prompt"),
        input_variables=["chat_history", "question"],
    )
    chain = history_prompt | get_request_llm(state)
    result = chain.invoke({"chat_history": chat_history_text, "question": question})
    return {"messages": [AIMessage(content=extract_text_content(result.content))]}


def general_llm(state: State):
    """
    Fetch general common knowledge result from the LLM.

    Args:
        state (State): The current state of the graph.

    Returns:
        dict: Updated messages from LLM.
    """
    result = get_request_llm(state).invoke(state["messages"])
    logger.debug("General LLM response: %s", result)
    return {"messages": result}


async def retriever_node(state: State):
    """
    Retrieve results from vector stores using the reAct agent.

    Args:
        state (State): The current state of the graph.

    Returns:
        dict: Updated messages with tool calls.
    """
    query = state["latest_query"]
    if query is None:
        raise ValueError("The retriever node requires a latest query.")
    answer, tool_calls = await run_retriever_agent(query)

    new_message = AIMessage(
        content=answer,
        additional_kwargs={"tool_calls": tool_calls},
    )

    return {
        "messages": [new_message]
    }


def grade(state: State):
    """
    Grade the results retrieved from vector stores.

    Args:
        state (State): The current state of the graph.

    Returns:
        dict: Updated state with binary_score.
    """
    grading_prompt = PromptTemplate(
        template=config.prompt("grading_prompt"),
        input_variables=["question", "context"]
    )
    context = extract_text_content(state["messages"][-1].content)
    question = state["latest_query"]

    llm_with_grade = get_request_llm(state).with_structured_output(Grade)

    chain_graded = grading_prompt | llm_with_grade
    result = chain_graded.invoke({"question": question, "context": context})

    logger.debug("Document grading result: %s", result)
    return {"messages": state["messages"], "binary_score": result.binary_score}


def rewrite_query(state: State):
    """
    Rewrite the query to get better retrieval results.

    Args:
        state (State): State of the question.

    Returns:
        dict: Updated latest_query.
    """
    query = state["latest_query"]
    rewrite_prompt = PromptTemplate(
        template=config.prompt("rewrite_prompt"),
        input_variables=["query"]
    )
    chain = rewrite_prompt | get_request_llm(state)
    result = chain.invoke({"query": query})

    return {
        "latest_query": extract_text_content(result.content),
        "rewrite_count": (state.get("rewrite_count") or 0) + 1,
    }


def generate(state: State):
    """
    Generate the final answer for the user.

    Args:
        state (State): State of the question.

    Returns:
        dict: Generated response.
    """
    context = extract_text_content(state["messages"][-1].content)
    question = state.get("latest_query") or ""

    generate_prompt = PromptTemplate(
        template=config.prompt("generate_prompt"),
        input_variables=["question", "context"]
    )

    generate_chain = generate_prompt | get_request_llm(state)
    result = generate_chain.invoke({"question": question, "context": context})

    return {"messages": [AIMessage(content=extract_text_content(result.content))]}


def web_search(state: State):
    """
    Search the web for the rewritten query.

    Args:
        state (State): The current state of the graph.

    Returns:
        dict: Search results as messages.
    """
    try:
        # Initialize the Tavily tool
        search_tool = TavilySearchResults()

        # Search a query
        result = search_tool.invoke(state["latest_query"])
        contents = [item["content"] for item in result if "content" in item]
        content = "\n\n".join(contents)
    except Exception:
        logger.exception("Web search failed")
        content = "Web search is currently unavailable. Please try again later."

    return {"messages": [AIMessage(content=content)]}


# Build the graph
graph = StateGraph(State)

graph.add_node("query_analysis", query_classifier)
graph.add_node("retriever", retriever_node)
graph.add_node("grade", grade)
graph.add_node("generate", generate)
graph.add_node("rewrite", rewrite_query)
graph.add_node("web_search", web_search)
graph.add_node("general_llm", general_llm)
graph.add_node("history_llm", history_llm)

graph.add_edge(START, "query_analysis")
graph.add_edge("web_search", "generate")
graph.add_edge("retriever", "grade")
graph.add_edge("rewrite", "retriever")
graph.add_conditional_edges("query_analysis", routing_tool)
graph.add_conditional_edges("grade", doc_tool)
graph.add_edge("generate", END)
graph.add_edge("general_llm", END)
graph.add_edge("history_llm", END)

builder = graph.compile()

