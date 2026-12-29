import unittest

from src.core.config import normalize_openai_model, settings
from src.llms.litellm import llm_freeapi
from src.rag.reAct_agent import react_agent
from src.rag.retriever_setup import embeddings


class ModelConfigTests(unittest.TestCase):
    def test_adds_openai_provider_prefix_to_custom_api_model_name(self):
        self.assertEqual(
            normalize_openai_model("nemotron-3.5-lightning"),
            "openai/nemotron-3.5-lightning",
        )

    def test_chat_and_agent_use_gemini_when_configured(self):
        if settings.LLM_PROVIDER == "gemini":
            self.assertEqual(llm_freeapi.model, f"gemini/{settings.GEMINI_MODEL}")
            self.assertIn(settings.GEMINI_MODEL, react_agent.model.model)

    def test_gemini_embeddings_use_the_configured_model(self):
        if settings.EMBEDDING_PROVIDER == "gemini":
            self.assertEqual(embeddings.model, settings.GEMINI_EMBEDDING_MODEL)


if __name__ == "__main__":
    unittest.main()