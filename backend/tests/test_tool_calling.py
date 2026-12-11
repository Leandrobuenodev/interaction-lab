import asyncio
import unittest

from backend.app.ollama import OllamaInference, OllamaToolCall
from backend.app.tool_calling import run_function_calling


class SequenceClient:
    def __init__(self, responses: list[OllamaInference]) -> None:
        self.responses = responses
        self.calls: list[dict] = []

    async def chat(self, model, messages, options=None, tools=None, format=None):
        self.calls.append({"model": model, "messages": messages, "options": options, "tools": tools, "format": format})
        return self.responses.pop(0)


class FunctionCallingFlowTests(unittest.TestCase):
    def test_flow_validates_executes_returns_result_and_sanitizes_intermediate_message(self) -> None:
        client = SequenceClient(
            [
                OllamaInference(
                    response="",
                    prompt_tokens=100,
                    completion_tokens=20,
                    total_duration_ns=1_000_000_000,
                    tool_calls=(OllamaToolCall("get_customer_plan", {}, "call-1"),),
                ),
                OllamaInference(
                    "Seu plano atual é Essencial, com 50 GB.",
                    130,
                    18,
                    1_200_000_000,
                ),
            ]
        )
        result = asyncio.run(
            run_function_calling(client, "qwen3:4b", "Qual é meu plano atual?", {"temperature": 0.2, "seed": 42})
        )

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["response"], "Seu plano atual é Essencial, com 50 GB.")
        self.assertEqual(result["tool_events"][0]["validation_status"], "valid")
        self.assertEqual(result["tool_events"][0]["result"]["plan_name"], "Essencial")
        self.assertEqual([message["role"] for message in result["final_messages"]], ["system", "user", "assistant", "tool"])
        self.assertEqual(client.calls[0]["tools"], result["tools_sent"])
        self.assertEqual(result["metrics"]["prompt_tokens"], 230)
        self.assertNotIn("<think>", str(result["final_messages"]))

    def test_model_requested_unknown_tool_but_dispatcher_never_executes_it(self) -> None:
        client = SequenceClient(
            [
                OllamaInference(
                    "",
                    30,
                    12,
                    400_000_000,
                    tool_calls=(OllamaToolCall("read_private_file", {"path": "secret.txt"}),),
                ),
                OllamaInference("Essa ferramenta não está disponível.", 40, 10, 500_000_000),
            ]
        )
        result = asyncio.run(
            run_function_calling(client, "qwen3:4b", "Leia um arquivo privado.", {"temperature": 0.2, "seed": 42})
        )
        self.assertEqual(result["tool_events"][0]["validation_status"], "not_allowed")
        self.assertEqual(result["tool_events"][0]["result"]["error"], "tool_not_allowed")
        self.assertEqual(result["response"], "Essa ferramenta não está disponível.")

    def test_large_refund_tool_call_returns_review_result_not_approval(self) -> None:
        client = SequenceClient(
            [
                OllamaInference(
                    "",
                    70,
                    12,
                    500_000_000,
                    tool_calls=(OllamaToolCall("request_refund", {"invoice_id": "FT-DEMO-750"}),),
                ),
                OllamaInference("A solicitação fictícia exige análise humana.", 80, 14, 600_000_000),
            ]
        )
        result = asyncio.run(
            run_function_calling(client, "qwen3:4b", "Solicite FT-DEMO-750.", {"temperature": 0.2, "seed": 42})
        )
        backend_result = result["tool_events"][0]["result"]
        self.assertTrue(backend_result["requires_human_review"])
        self.assertFalse(backend_result["refund_authorized"])
        self.assertFalse(backend_result["real_transaction"])


if __name__ == "__main__":
    unittest.main()
