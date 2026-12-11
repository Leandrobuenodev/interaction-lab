import asyncio
import unittest

from backend.app.ollama import OllamaClient, OllamaResponseError, _public_response


class PublicResponseTests(unittest.TestCase):
    def test_removes_thinking_and_keeps_final_answer(self) -> None:
        response = "<think>internal content</think>\nResposta final."
        self.assertEqual(_public_response(response), "Resposta final.")

    def test_removes_multiple_thinking_blocks_case_insensitively(self) -> None:
        response = "<THINK>primeiro</THINK> Sim. <think>segundo</think>"
        self.assertEqual(_public_response(response), "Sim.")

    def test_orphan_closing_tag_discards_preceding_content(self) -> None:
        response = "conteúdo interno sem abertura Resposta final.</think> Resposta segura."
        self.assertEqual(_public_response(response), "Resposta segura.")

    def test_unclosed_thinking_fails_closed(self) -> None:
        with self.assertRaises(OllamaResponseError):
            _public_response("Resposta final. <think>conteúdo interno sem fechamento")

    def test_empty_visible_answer_fails_closed(self) -> None:
        with self.assertRaises(OllamaResponseError):
            _public_response("<think>somente conteúdo interno</think>")


class OllamaChatPayloadTests(unittest.TestCase):
    def test_chat_forwards_tools_and_schema_and_does_not_return_thinking_with_tool_call(self) -> None:
        class StubClient(OllamaClient):
            def __init__(self) -> None:
                self.request_body = None
                self._inference_lock = asyncio.Lock()

            async def _request(self, method, path, **kwargs):
                self.request_body = kwargs["json"]
                return {
                    "message": {
                        "role": "assistant",
                        "content": "<think>internal content</think>",
                        "tool_calls": [
                            {"id": "call-1", "function": {"name": "get_customer_plan", "arguments": {}}}
                        ],
                    },
                    "prompt_eval_count": 30,
                    "eval_count": 9,
                    "total_duration": 500_000_000,
                }

        client = StubClient()
        tools = [{"type": "function", "function": {"name": "get_customer_plan"}}]
        schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}}
        result = asyncio.run(
            client.chat(
                "qwen3:4b",
                [{"role": "user", "content": "consulta"}],
                options={"temperature": 0},
                tools=tools,
                format=schema,
            )
        )

        self.assertEqual(client.request_body["tools"], tools)
        self.assertEqual(client.request_body["format"], schema)
        self.assertFalse(client.request_body["think"])
        self.assertEqual(client.request_body["keep_alive"], -1)
        self.assertEqual(result.response, "")
        self.assertEqual(result.tool_calls[0].name, "get_customer_plan")
        self.assertEqual(result.tool_calls[0].arguments, {})

    def test_tool_call_without_visible_content_is_not_a_final_answer(self) -> None:
        class StubClient(OllamaClient):
            def __init__(self) -> None:
                self._inference_lock = asyncio.Lock()

            async def _request(self, method, path, **kwargs):
                return {"message": {"role": "assistant", "content": "<think>internal</think>"}}

        with self.assertRaises(OllamaResponseError):
            asyncio.run(StubClient().chat("qwen3:4b", [{"role": "user", "content": "consulta"}]))


if __name__ == "__main__":
    unittest.main()
