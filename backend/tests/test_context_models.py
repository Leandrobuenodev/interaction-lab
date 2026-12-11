import json
import unittest
from dataclasses import replace
from unittest.mock import patch

import httpx

from backend.app import context_models
from backend.app.context_models import ContextModelController, ContextModelError
from backend.app.ollama import OllamaClient


class StandaloneContextModelTests(unittest.IsolatedAsyncioTestCase):
    def make_controller(self, url: str = "", manager_path: str = "") -> ContextModelController:
        client = OllamaClient("http://127.0.0.1:11434", 1)
        self.addAsyncCleanup(client.close)
        settings = replace(
            context_models.settings,
            ollama_base_url="http://127.0.0.1:11434",
            llama_cpp_base_url=url,
            model_manager_path=manager_path,
        )
        self.enterContext(patch.object(context_models, "settings", settings))
        controller = ContextModelController(client, 1)
        self.addAsyncCleanup(controller.close)
        return controller

    async def set_transport(self, controller, handler):
        await controller.close()
        controller._http = httpx.AsyncClient(transport=httpx.MockTransport(handler))

    async def test_no_manager_import_and_no_alternate_provider_when_unconfigured(self):
        loader = self.enterContext(patch.object(context_models, "_load_model_manager_module"))
        controller = self.make_controller()
        requests = []

        def handle(request):
            requests.append(request.url.path)
            return httpx.Response(200, json={"models": [{"name": context_models.QWEN_ID}]})

        await self.set_transport(controller, handle)
        await controller.prepare_ollama_inference()
        state = await controller.status()
        loader.assert_not_called()
        self.assertEqual(set(requests), {"/api/tags", "/api/ps"})
        self.assertTrue(state["models"]["qwen"]["available"])
        self.assertFalse(state["models"]["bonsai"]["available"])

    async def test_direct_provider_uses_reported_model_and_never_switches_processes(self):
        loader = self.enterContext(patch.object(context_models, "_load_model_manager_module"))
        controller = self.make_controller("http://127.0.0.1:8080", "unused-manager.py")
        messages = [{"role": "user", "content": "Pergunta fictícia"}]
        calls = []

        def handle(request):
            if request.url.path in {"/api/tags", "/api/ps"}:
                return httpx.Response(200, json={"models": [{"name": context_models.QWEN_ID}]})
            if request.url.path == "/health":
                return httpx.Response(200, json={"status": "ok"})
            if request.url.path == "/v1/models":
                return httpx.Response(200, json={"data": [{"id": "fixture-model"}]})
            self.assertEqual(request.url.path, "/v1/chat/completions")
            self.assertEqual(request.method, "POST")
            calls.append(json.loads(request.content))
            return httpx.Response(200, json={
                "choices": [{"message": {"content": "Resposta de teste"}}],
                "usage": {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15},
            })

        await self.set_transport(controller, handle)
        state = await controller.select_model("bonsai")
        result = await controller.infer_bonsai(messages, {"temperature": 0.2, "seed": 42})
        loader.assert_not_called()
        self.assertTrue(state["models"]["bonsai"]["available"])
        self.assertFalse(state["conflict"])
        self.assertEqual(calls, [{
            "model": "fixture-model",
            "messages": messages,
            "stream": False,
            "temperature": 0.2,
            "seed": 42,
        }])
        self.assertEqual(result[:4], ("Resposta de teste", 12, 3, 15))

    async def test_selection_hides_unexpected_manager_error_details(self):
        controller = self.make_controller()
        with patch.object(controller, "_select_model_locked", side_effect=RuntimeError("private details")):
            with self.assertRaises(ContextModelError) as caught:
                await controller.select_model("bonsai")
        self.assertEqual(str(caught.exception), "Não foi possível ativar o modelo local.")
