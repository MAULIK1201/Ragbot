import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from langchain_core.messages import AIMessage

from src.api import routes
from src.models.query_request import QueryRequest


class RagQueryTests(unittest.IsolatedAsyncioTestCase):
    async def test_returns_and_stores_only_text_content(self):
        history = SimpleNamespace(
            add_message=AsyncMock(),
            get_messages=AsyncMock(return_value=[]),
        )
        answer = AIMessage(content=[
            {"type": "thinking", "thinking": "internal reasoning"},
            {"type": "text", "text": "Hello!"},
        ])

        with (
            patch.object(
                routes.ChatHistory,
                "get_session_history",
                return_value=history,
            ),
            patch.object(
                routes.builder,
                "ainvoke",
                new_callable=AsyncMock,
                return_value={"messages": [answer]},
            ),
        ):
            response = await routes.rag_query(
                QueryRequest(query="hello", session_id="test-session")
            )

        self.assertEqual(response, {"result": {"content": "Hello!"}})
        saved_answer = history.add_message.call_args_list[-1].args[0]
        self.assertEqual(saved_answer.content, "Hello!")


if __name__ == "__main__":
    unittest.main()
