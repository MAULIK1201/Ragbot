import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from src.rag import reAct_agent
from src.rag import graph_builder


class FakeSessionService:
    async def create_session(self, *, app_name: str, user_id: str):
        return SimpleNamespace(id="test-session")


class FakeRunner:
    events = []

    def __init__(self, **kwargs):
        pass

    async def run_async(self, **kwargs):
        for event in self.events:
            yield event


class RunRetrieverAgentTests(unittest.TestCase):
    def run_agent_with_events(self, events):
        FakeRunner.events = events
        with (
            patch.object(reAct_agent, "InMemorySessionService", FakeSessionService),
            patch.object(reAct_agent, "Runner", FakeRunner),
        ):
            return asyncio.run(reAct_agent.run_retriever_agent("test query"))

    def test_returns_final_answer_and_adk_tool_calls(self):
        events = [
            SimpleNamespace(
                content=SimpleNamespace(
                    parts=[
                        SimpleNamespace(
                            function_call=SimpleNamespace(
                                name="search_uploaded_documents",
                                args={"query": "test query"},
                            ),
                            text=None,
                        )
                    ]
                ),
                is_final_response=lambda: False,
            ),
            SimpleNamespace(
                content=SimpleNamespace(
                    parts=[
                        SimpleNamespace(
                            function_call=None,
                            text="Answer from uploaded documents.",
                        )
                    ]
                ),
                is_final_response=lambda: True,
            ),
        ]

        answer, tool_calls = self.run_agent_with_events(events)

        self.assertEqual(answer, "Answer from uploaded documents.")
        self.assertEqual(
            tool_calls,
            [{
                "tool": "search_uploaded_documents",
                "input": {"query": "test query"},
            }],
        )

    def test_search_tool_uses_existing_retriever(self):
        retriever_tool = Mock()
        retriever_tool.invoke.return_value = "retrieved document text"

        with patch(
            "src.rag.retriever_setup.get_retriever",
            return_value=retriever_tool,
        ):
            result = reAct_agent.search_uploaded_documents("test query")

        retriever_tool.invoke.assert_called_once_with({"query": "test query"})
        self.assertEqual(result, {"results": "retrieved document text"})

    def test_raises_when_no_final_answer_is_emitted(self):
        events = [
            SimpleNamespace(
                content=None,
                is_final_response=lambda: False,
            )
        ]

        with self.assertRaisesRegex(RuntimeError, "no final answer"):
            self.run_agent_with_events(events)


class RetrieverNodeTests(unittest.IsolatedAsyncioTestCase):
    async def test_adk_answer_and_tool_calls_are_added_to_graph_state(self):
        tool_calls = [{
            "tool": "search_uploaded_documents",
            "input": {"query": "test query"},
        }]
        with patch.object(
            graph_builder,
            "run_retriever_agent",
            new_callable=AsyncMock,
            return_value=("retrieved answer", tool_calls),
        ):
            result = await graph_builder.retriever_node({
                "messages": [],
                "binary_score": None,
                "route": None,
                "latest_query": "test query",
            })

        message = result["messages"][0]
        self.assertEqual(message.content, "retrieved answer")
        self.assertEqual(message.additional_kwargs["tool_calls"], tool_calls)


class GeneralLLMNodeTests(unittest.TestCase):
    def test_general_queries_use_freellmapi_instead_of_openrouter(self):
        messages = [Mock()]
        answer = Mock()
        with patch.object(graph_builder, "get_request_llm") as get_request_llm:
            get_request_llm.return_value.invoke.return_value = answer
            result = graph_builder.general_llm({"messages": messages})

        get_request_llm.return_value.invoke.assert_called_once_with(messages)
        self.assertIs(result["messages"], answer)


if __name__ == "__main__":
    unittest.main()
