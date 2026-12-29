from google.adk.agents import Agent
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent
from google.adk.models.lite_llm import LiteLlm
from google.adk.tools.agent_tool import AgentTool
from google.adk.tools.mcp_tool.mcp_toolset import (
    McpToolset,
    StreamableHTTPConnectionParams,
)

from .config import settings


model_name = settings.model
if not model_name.startswith("openrouter/"):
    model_name = f"openrouter/{model_name}"

root_agent = Agent(
    name="orchestrator",
    model=LiteLlm(
        model=model_name,
        temperature=0.2,
        api_key=settings.api_key,
    ),
    description="Central orchestrator for a multi-agent system.",
    instruction="""
You are the coordinator for a small multi-agent system. Delegate rather than
pretend to have performed work that was not done.

Use research_agent for research-oriented analysis of information supplied by
the user. It does not have live web-search access.
Use data_agent for structured data analysis and calculations based on the
user's request.
Use MCP search and document tools for the sample document collection, and the
MCP calculator for exact arithmetic. Do not invent documents or tool results.
When a request needs more than one specialist, call each relevant tool and
combine the results, clearly noting limitations or failures.
""",
    tools=[
        AgentTool(agent=research_agent),
        AgentTool(agent=data_agent),
        mcp_tools,
    ],
)
