import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.ollama import OllamaInference, OllamaToolCall
from backend.app.structured_outputs import TelariaStructuredOutput


class FeatureOllamaStub:
    def __init__(self, responses: list[OllamaInference]) -> None:
        self.responses = responses
        self.chat_requests: list[dict] = []

    async def model_names(self) -> list[str]:
        return ["qwen3:4b"]

    async def chat(self, model, messages, options=None, tools=None, format=None):
        self.chat_requests.append(
            {"model": model, "messages": messages, "options": options, "tools": tools, "format": format}
        )
        return self.responses.pop(0)

    async def close(self) -> None:
        return None


class Sprint03ApiTests(unittest.TestCase):
    def setUp(self) -> None:
        # These HTTP contract tests do not exercise local model management.
        controller = self.enterContext(patch("backend.app.main.ContextModelController"))
        controller.return_value.close = AsyncMock()

    def test_tools_endpoint_lists_only_public_backend_functions(self) -> None:
        with TestClient(app) as client:
            response = client.get("/api/function-tool-calling/tools")
        self.assertEqual(response.status_code, 200)
        tools = response.json()["tools"]
        self.assertEqual([item["name"] for item in tools], ["get_customer_plan", "request_refund"])
        self.assertTrue(all(item["source"].startswith("def ") for item in tools))

    def test_function_call_endpoint_returns_real_tool_trace_from_model_messages(self) -> None:
        stub = FeatureOllamaStub(
            [
                OllamaInference(
                    "",
                    95,
                    17,
                    700_000_000,
                    (OllamaToolCall("get_customer_plan", {}, "call-1"),),
                ),
                OllamaInference("Seu plano atual é Essencial.", 115, 12, 900_000_000),
            ]
        )
        with patch("backend.app.main.OllamaClient", return_value=stub):
            with TestClient(app) as client:
                response = client.post(
                    "/api/function-tool-calling/run",
                    json={"question": "Qual é meu plano atual?"},
                )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["tool_events"][0]["validation_status"], "valid")
        self.assertEqual(body["tool_events"][0]["result"]["plan_name"], "Essencial")
        self.assertEqual(stub.chat_requests[0]["tools"], body["tools_sent"])
        self.assertIn("tool", [message["role"] for message in body["final_messages"]])
        self.assertEqual(body["response"], "Seu plano atual é Essencial.")

    def test_tool_request_rejects_extra_customer_identity(self) -> None:
        stub = FeatureOllamaStub([])
        with patch("backend.app.main.OllamaClient", return_value=stub):
            with TestClient(app) as client:
                response = client.post(
                    "/api/function-tool-calling/run",
                    json={"question": "Qual é meu plano?", "customer_id": "cliente-002"},
                )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(stub.chat_requests, [])

    def test_structured_schema_endpoint_includes_distinct_non_inference_fixtures(self) -> None:
        with TestClient(app) as client:
            response = client.get("/api/structured-outputs/schema")
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["schema"]["properties"], TelariaStructuredOutput.model_json_schema()["properties"])
        fixtures = body["validation_fixtures"]
        self.assertTrue(all(item["generated_by_model"] is False for item in fixtures))
        self.assertTrue(fixtures[0]["structural_valid"])
        self.assertFalse(fixtures[1]["structural_valid"])
        self.assertFalse(fixtures[2]["semantic_valid"])

    def test_structured_run_passes_generated_pydantic_schema_to_ollama(self) -> None:
        output = (
            '{"intent":"plan_lookup","status":"answered","plan_name":"Essencial",'
            '"monthly_price_brl":59.9,"invoice_id":null,"refund_amount_brl":null,'
            '"requires_human_review":false,"message":"O Essencial custa R$ 59,90 por mês."}'
        )
        stub = FeatureOllamaStub([OllamaInference(output, 160, 48, 1_400_000_000)])
        with patch("backend.app.main.OllamaClient", return_value=stub):
            with TestClient(app) as client:
                response = client.post(
                    "/api/structured-outputs/run",
                    json={"question": "Qual é o preço do plano Essencial?"},
                )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(stub.chat_requests[0]["format"], body["schema"])
        self.assertTrue(body["validation"]["structural_valid"])
        self.assertTrue(body["validation"]["semantic_valid"])

    def test_invalid_model_json_is_visible_as_failed_validation_not_success(self) -> None:
        stub = FeatureOllamaStub([OllamaInference("{not-json}", 18, 5, 400_000_000)])
        with patch("backend.app.main.OllamaClient", return_value=stub):
            with TestClient(app) as client:
                response = client.post(
                    "/api/structured-outputs/run",
                    json={"question": "Qual é o preço do plano Essencial?"},
                )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["raw_model_output"], "{not-json}")
        self.assertFalse(body["validation"]["structural_valid"])
        self.assertIsNone(body["validation"]["semantic_valid"])


if __name__ == "__main__":
    unittest.main()
