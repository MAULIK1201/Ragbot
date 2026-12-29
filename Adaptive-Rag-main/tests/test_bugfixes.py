"""Regression tests for backend bug fixes."""

import asyncio
import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fastapi import HTTPException
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from pydantic import ValidationError

from src.api import auth_routes, routes
from src.core.config import settings
from src.models.query_request import QueryRequest
from src.rag import document_upload, graph_builder, reAct_agent
from src.tools import graph_tools


class ConfigAndAgentTests(unittest.TestCase):
    def test_adk_agent_uses_configured_provider(self):
        if settings.LLM_PROVIDER == "gemini":
            self.assertIn(settings.GEMINI_MODEL, reAct_agent.react_agent.model.model)
        elif settings.LLM_PROVIDER in ("freellmapi", "freellm"):
            additional_args = reAct_agent.react_agent.model._additional_args
            self.assertEqual(additional_args.get("api_base"), settings.FREELLMAPI_BASE_URL)

    def test_blank_query_fields_are_rejected(self):
        with self.assertRaises(ValidationError):
            QueryRequest(query="   ", session_id="abc")
        with self.assertRaises(ValidationError):
            QueryRequest(query="hello", session_id=" ")


class GraphRoutingTests(unittest.TestCase):
    def test_rewrite_loop_is_bounded(self):
        self.assertEqual(
            graph_tools.doc_tool({"binary_score": "no", "rewrite_count": 0}),
            "rewrite",
        )
        self.assertEqual(
            graph_tools.doc_tool(
                {"binary_score": "no", "rewrite_count": graph_tools.MAX_REWRITES}
            ),
            "web_search",
        )
        self.assertEqual(
            graph_tools.doc_tool({"binary_score": "yes", "rewrite_count": 5}),
            "generate",
        )

    def test_unknown_route_defaults_to_general_llm(self):
        self.assertEqual(graph_tools.routing_tool({"route": "unexpected"}), "general_llm")
        self.assertEqual(graph_tools.routing_tool({"route": "search"}), "web_search")
        self.assertEqual(graph_tools.routing_tool({"route": "index"}), "retriever")

    def test_verify_answer_compares_answer_against_context(self):
        captured = {}

        def capture_prompt(inputs):
            captured.update(inputs)
            return "formatted prompt"

        chain = RunnableLambda(lambda _: SimpleNamespace(faithful=True))
        with (
            patch.object(graph_tools, "llm_freeapi") as mocked_llm,
            patch.object(
                graph_tools,
                "PromptTemplate",
                return_value=RunnableLambda(capture_prompt),
            ),
        ):
            mocked_llm.with_structured_output.return_value = chain
            result = graph_tools.verify_answer({
                "messages": [AIMessage(content="retrieved context"), AIMessage(content="final answer")],
                "route": "index",
                "latest_query": "question",
                "rewrite_count": 0,
            })

        self.assertEqual(result, "__end__")
        self.assertEqual(captured["context"], "retrieved context")
        self.assertEqual(captured["final_answer"], "final answer")

    def test_web_search_failure_returns_graceful_message(self):
        with patch.object(
            graph_builder,
            "TavilySearchResults",
            side_effect=RuntimeError("missing key"),
        ):
            result = graph_builder.web_search({"latest_query": "news"})
        self.assertIsInstance(result["messages"][0], AIMessage)
        self.assertIn("unavailable", result["messages"][0].content)


class AuthTests(unittest.TestCase):
    def test_credentials_are_stripped(self):
        credentials = auth_routes.UserCredentials(username="  alice  ", password="  secret  ")
        self.assertEqual(credentials.username, "alice")
        self.assertEqual(credentials.password, "secret")

    def test_expired_api_tokens_are_rejected(self):
        original_tokens = dict(auth_routes.api_tokens)
        auth_routes.api_tokens.clear()
        try:
            token = auth_routes.init_authentication()["api_token"]
            self.assertIn(token, auth_routes.api_tokens)
            auth_routes.api_tokens[token] = 0.0
            with self.assertRaises(HTTPException) as ctx:
                auth_routes._require_api_token(token)
            self.assertEqual(ctx.exception.status_code, 401)
            self.assertNotIn(token, auth_routes.api_tokens)
        finally:
            auth_routes.api_tokens.clear()
            auth_routes.api_tokens.update(original_tokens)


class UploadRouteTests(unittest.IsolatedAsyncioTestCase):
    async def test_accepts_unicode_description_from_form_field(self):
        fake_file = SimpleNamespace(filename="notes.txt")
        with patch.object(routes, "documents", return_value=True) as mocked:
            response = await routes.upload_file(
                file=fake_file,
                description="हिंदी दस्तावेज़",
                x_description=None,
            )
        self.assertEqual(response, {"status": True})
        mocked.assert_called_once_with("हिंदी दस्तावेज़", fake_file)

    async def test_description_header_remains_supported(self):
        fake_file = SimpleNamespace(filename="notes.txt")
        with patch.object(routes, "documents", return_value=True) as mocked:
            await routes.upload_file(file=fake_file, description=None, x_description="Header desc")
        mocked.assert_called_once_with("Header desc", fake_file)

    async def test_missing_description_returns_400(self):
        with self.assertRaises(HTTPException) as ctx:
            await routes.upload_file(file=SimpleNamespace(filename="notes.txt"))
        self.assertEqual(ctx.exception.status_code, 400)


class DocumentUploadTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.description_path = Path(self.temp_dir.name) / "description.txt"

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_case_insensitive_extension_and_description_persisted(self):
        fake_file = SimpleNamespace(filename="NOTES.TXT", file=io.BytesIO(b"hello world"))
        with (
            patch.object(document_upload, "DESCRIPTION_FILE", self.description_path),
            patch.object(document_upload, "enhance_description_with_llm", return_value="Enhanced"),
            patch.object(document_upload, "retriever_chain", return_value=True) as indexed,
        ):
            result = document_upload.documents("My notes", fake_file)

        self.assertTrue(result)
        indexed.assert_called_once()
        self.assertEqual(self.description_path.read_text(encoding="utf-8"), "Enhanced")

    def test_invalid_or_missing_filename_returns_400(self):
        for filename in (None, "image.png"):
            fake_file = SimpleNamespace(filename=filename, file=io.BytesIO(b"data"))
            with self.assertRaises(HTTPException) as ctx:
                document_upload.documents("desc", fake_file)
            self.assertEqual(ctx.exception.status_code, 400)

    def test_failed_indexing_does_not_persist_description(self):
        self.description_path.write_text("Previous description", encoding="utf-8")
        fake_file = SimpleNamespace(filename="notes.txt", file=io.BytesIO(b"hello world"))
        with (
            patch.object(document_upload, "DESCRIPTION_FILE", self.description_path),
            patch.object(document_upload, "enhance_description_with_llm", return_value="New"),
            patch.object(document_upload, "retriever_chain", return_value=False),
        ):
            self.assertFalse(document_upload.documents("desc", fake_file))
        self.assertEqual(self.description_path.read_text(encoding="utf-8"), "Previous description")


class ChatHistoryOrderingTests(unittest.IsolatedAsyncioTestCase):
    async def test_sort_uses_id_as_tiebreaker(self):
        from src.memory import chat_history_mongo

        cursor = Mock()
        cursor.sort = Mock(return_value=cursor)
        cursor.to_list = AsyncMock(return_value=[])
        collection = Mock()
        collection.find = Mock(return_value=cursor)

        with patch.object(chat_history_mongo, "collection", collection):
            messages = await chat_history_mongo.MongoDBChatMessageHistory("s1").get_messages()

        self.assertEqual(messages, [])
        cursor.sort.assert_called_once_with([("timestamp", 1), ("_id", 1)])


if __name__ == "__main__":
    unittest.main()
