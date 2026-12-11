import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.ollama import (
    OllamaInference,
    OllamaResponseError,
    OllamaTimeoutError,
    OllamaUnavailableError,
)
from backend.app.prompt_store import load_prompt_version


class StubOllamaClient:
    def __init__(self, error: Exception | None = None, models: list[str] | None = None) -> None:
        self.error = error
        self.models = models if models is not None else ["qwen3:4b"]
        self.generate_call: dict[str, object] | None = None
        self.chat_messages: list[dict[str, str]] | None = None

    async def model_names(self) -> list[str]:
        if isinstance(self.error, OllamaUnavailableError):
            raise self.error
        return self.models

    async def generate(self, model: str, prompt: str, system: str | None = None, options=None) -> OllamaInference:
        self.generate_call = {"model": model, "prompt": prompt, "system": system, "options": options}
        if self.error is not None:
            raise self.error
        return OllamaInference("Resposta real do stub de integração.", 120, 24, 1_500_000_000)

    async def chat(self, model: str, messages: list[dict[str, str]], options=None) -> OllamaInference:
        self.chat_messages = messages
        if self.error is not None:
            raise self.error
        return OllamaInference("Resposta real do stub de Context Engineering.", 240, 31, 2_000_000_000)

    async def close(self) -> None:
        return None


class ApiArtifactTests(unittest.TestCase):
    def setUp(self) -> None:
        # These HTTP contract tests do not exercise local model management.
        controller = self.enterContext(patch("backend.app.main.ContextModelController"))
        controller.return_value.close = AsyncMock()

    def test_prompt_versions_endpoint_returns_repository_content(self) -> None:
        stub = StubOllamaClient()
        with patch("backend.app.main.OllamaClient", return_value=stub):
            with TestClient(app) as client:
                response = client.get("/api/prompt-engineering/versions")
        self.assertEqual(response.status_code, 200)
        versions = response.json()["versions"]
        self.assertEqual([item["version"] for item in versions], ["v1", "v2", "v3"])
        self.assertEqual(versions[1]["content"], load_prompt_version("v2").content)

    def test_temporary_prompt_is_sent_and_does_not_replace_repository_version(self) -> None:
        stub = StubOllamaClient()
        temporary_prompt = "Instrução temporária para este teste."
        original_prompt = load_prompt_version("v2").content
        with patch("backend.app.main.OllamaClient", return_value=stub):
            with TestClient(app) as client:
                response = client.post(
                    "/api/prompt-engineering/run",
                    json={
                        "version": "v2",
                        "question": "Qual é o preço do plano Essencial?",
                        "prompt_override": temporary_prompt,
                    },
                )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(stub.generate_call["system"], temporary_prompt)
        self.assertTrue(body["temporary_prompt"])
        self.assertEqual(body["effective_prompt"], temporary_prompt)
        self.assertIn("Catálogo de planos", stub.generate_call["prompt"])
        self.assertEqual(body["metrics"]["total_tokens"], 144)
        self.assertEqual(load_prompt_version("v2").content, original_prompt)

    def test_context_trace_is_the_exact_message_list_sent_to_ollama(self) -> None:
        stub = StubOllamaClient()
        with patch("backend.app.main.OllamaClient", return_value=stub):
            with TestClient(app) as client:
                response = client.post(
                    "/api/context-engineering/run",
                    json={
                        "strategy": "selected",
                        "question": "Qual é meu plano atual e quais planos custam menos?",
                    },
                )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(stub.chat_messages, body["context"]["final_messages"])
        self.assertEqual(body["context"]["strategy"], "selected")
        serialized = str(body["context"])
        self.assertNotIn("cliente-002", serialized)
        self.assertNotIn("Bruno Reis", serialized)

    def test_caller_cannot_choose_another_customer(self) -> None:
        stub = StubOllamaClient()
        with patch("backend.app.main.OllamaClient", return_value=stub):
            with TestClient(app) as client:
                response = client.post(
                    "/api/context-engineering/run",
                    json={"strategy": "broad", "question": "Qual é meu plano?", "customer_id": "cliente-002"},
                )
        self.assertEqual(response.status_code, 422)
        self.assertIsNone(stub.chat_messages)

    def test_model_absence_does_not_trigger_generation(self) -> None:
        stub = StubOllamaClient(models=[])
        with patch("backend.app.main.OllamaClient", return_value=stub):
            with TestClient(app) as client:
                response = client.post(
                    "/api/prompt-engineering/run",
                    json={"version": "v1", "question": "Qual é o preço do Essencial?"},
                )
        self.assertEqual(response.status_code, 503)
        self.assertIsNone(stub.generate_call)

    def test_integration_failures_map_to_non_success_http_statuses(self) -> None:
        cases = [
            (OllamaTimeoutError(), 504),
            (OllamaUnavailableError(), 503),
            (OllamaResponseError(), 502),
        ]
        for error, expected_status in cases:
            with self.subTest(status=expected_status):
                stub = StubOllamaClient(error=error)
                with patch("backend.app.main.OllamaClient", return_value=stub):
                    with TestClient(app) as client:
                        response = client.post(
                            "/api/prompt-engineering/run",
                            json={"version": "v1", "question": "Qual é o preço do Essencial?"},
                        )
                self.assertEqual(response.status_code, expected_status)
                self.assertNotIn("Resposta real", response.text)


if __name__ == "__main__":
    unittest.main()
