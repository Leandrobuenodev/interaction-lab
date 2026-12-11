from __future__ import annotations

import asyncio
import importlib.util
import time
from pathlib import Path
from typing import Any, Literal

import httpx

from .config import settings
from .ollama import OllamaClient, OllamaModelBusyError, OllamaResponseError, _public_response

ContextModelId = Literal["qwen", "bonsai"]
QWEN_ID = settings.ollama_model
WINDOWS_BONSAI_PORT = 8080


class ContextModelError(RuntimeError):
    def __init__(self, message: str, status_code: int = 503) -> None:
        super().__init__(message)
        self.status_code = status_code


def _load_model_manager_module(path: str):
    try:
        spec = importlib.util.spec_from_file_location("interaction_lab_model_manager", Path(path).expanduser())
        if spec is None or spec.loader is None:
            raise ImportError
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except Exception as error:
        raise ContextModelError("Não foi possível carregar o gerenciador local de modelos.") from error
    return module


class ContextModelController:
    """Coordinates the two local providers used by Context Engineering."""

    def __init__(self, ollama: OllamaClient, timeout_seconds: float) -> None:
        self.ollama = ollama
        self.timeout_seconds = timeout_seconds
        self._manager_module = None
        self._manager = None
        self._bonsai_url = settings.llama_cpp_base_url
        if settings.model_manager_path and not self._bonsai_url:
            self._manager_module = _load_model_manager_module(settings.model_manager_path)
            self._gateway = self._manager_module.wsl_gateway()
            self._bonsai_url = f"http://{self._gateway}:{WINDOWS_BONSAI_PORT}"
            self._manager = self._create_manager()
        self._http = httpx.AsyncClient(
            timeout=httpx.Timeout(
                timeout_seconds,
                connect=min(timeout_seconds, 5.0),
                write=min(timeout_seconds, 10.0),
                pool=min(timeout_seconds, 5.0),
            ),
            trust_env=False,
        )
        self._loading_model: ContextModelId | None = None
        self._last_error: str | None = None

    def _create_manager(self):
        def powershell(script: str, **kwargs: Any) -> str:
            # The optional manager runs on Windows and checks Ollama on the WSL gateway.
            script = script.replace("http://127.0.0.1:11434", f"http://{self._gateway}:11434")
            # Check the bind address used by the managed server.
            if "Get-NetTCPConnection -State Listen -LocalPort 8080" in script and "-LocalAddress" not in script:
                gateway = self._manager_module.ps_quote(self._gateway)
                script = (
                    f"$c=Get-NetTCPConnection -State Listen -LocalPort 8080 -LocalAddress {gateway} "
                    "-ErrorAction SilentlyContinue; if($c){'occupied'}else{'free'}"
                )
            return self._manager_module.run_powershell(script, **kwargs)

        return self._manager_module.ModelManager(
            output=lambda _: None,
            ps=powershell,
        )

    async def close(self) -> None:
        await self._http.aclose()

    async def _manager_status(self) -> dict[str, Any] | None:
        if self._manager is None:
            return None
        return await asyncio.to_thread(self._manager.status, print_status=False)

    async def _bonsai_json(self, path: str, timeout: float = 3) -> dict[str, Any] | None:
        if not self._bonsai_url:
            return None
        return await self._get_json(self._bonsai_url + path, timeout=timeout)

    async def status(self) -> dict[str, Any]:
        ollama_tags, ollama_processes, bonsai_health, bonsai_models, manager_status = await asyncio.gather(
            self._ollama_json("GET", "/api/tags", timeout=5),
            self._ollama_json("GET", "/api/ps", timeout=5),
            self._bonsai_json("/health"),
            self._bonsai_json("/v1/models"),
            self._manager_status(),
            return_exceptions=True,
        )

        qwen_installed = (
            isinstance(ollama_tags, dict)
            and any(
                isinstance(model, dict) and model.get("name") == QWEN_ID
                for model in ollama_tags.get("models", [])
            )
        )
        ollama_models = (
            ollama_processes.get("models", [])
            if isinstance(ollama_processes, dict) and isinstance(ollama_processes.get("models"), list)
            else []
        )
        qwen_loaded = any(
            isinstance(model, dict) and QWEN_ID in (model.get("name"), model.get("model"))
            for model in ollama_models
        )
        qwen_other_loaded = [
            model.get("name") or model.get("model")
            for model in ollama_models
            if isinstance(model, dict) and QWEN_ID not in (model.get("name"), model.get("model"))
        ]

        model_rows = bonsai_models.get("data", []) if isinstance(bonsai_models, dict) else []
        bonsai_ids = [
            model["id"]
            for model in model_rows
            if isinstance(model, dict) and isinstance(model.get("id"), str)
        ]
        bonsai_loaded = (
            isinstance(bonsai_health, dict)
            and bonsai_health.get("status") == "ok"
            and len(bonsai_ids) == 1
        )
        runtime = manager_status.get("runtime", {}) if isinstance(manager_status, dict) else {}
        bonsai_installed = bool(runtime.get("bonsai_installed")) or bonsai_loaded
        active = [model for model, loaded in (("qwen", qwen_loaded), ("bonsai", bonsai_loaded)) if loaded]

        return {
            "selected_model": active[0] if len(active) == 1 else None,
            "loading_model": self._loading_model,
            "error": self._last_error,
            "conflict": self._manager is not None and (len(active) > 1 or bool(qwen_other_loaded)),
            "models": {
                "qwen": {
                    "available": bool(qwen_installed),
                    "loaded": qwen_loaded,
                },
                "bonsai": {
                    "available": bool(bonsai_installed),
                    "loaded": bonsai_loaded,
                },
            },
            "other_ollama_models": qwen_other_loaded,
        }

    async def select_model(self, model: ContextModelId) -> dict[str, Any]:
        async with self.ollama.inference_lock:
            self._loading_model = model
            self._last_error = None
            try:
                await self._select_model_locked(model, load_qwen=True)
                self._loading_model = None
                return await self.status()
            except ContextModelError as error:
                self._last_error = str(error)
                raise
            except Exception as error:
                safe_message = "Não foi possível ativar o modelo local."
                self._last_error = safe_message
                raise ContextModelError(safe_message) from error
            finally:
                self._loading_model = None

    async def _select_model_locked(self, model: ContextModelId, *, load_qwen: bool = False) -> None:
        current = await self.status()
        if not current["models"][model]["available"]:
            label = "Qwen3 4B" if model == "qwen" else "Bonsai 2 27B"
            raise ContextModelError(f"{label} não está instalado ou acessível neste computador.", 503)

        if self._manager is None:
            # The operator owns both servers in direct mode.
            return

        if model == "bonsai":
            if current["other_ollama_models"]:
                raise ContextModelError(
                    "Há outro modelo carregado no Ollama. Ele foi mantido ativo e o Bonsai não foi iniciado.",
                    409,
                )
            if current["models"]["qwen"]["loaded"]:
                await self._unload_qwen()
            current = await self.status()
            if current["models"]["bonsai"]["loaded"]:
                if current["models"]["qwen"]["loaded"]:
                    raise ContextModelError("O Qwen não foi descarregado antes da inferência do Bonsai.", 409)
                return
            if not await self._wait_for_bonsai_unloaded():
                raise ContextModelError("A porta do PrismML já responde, mas não é possível confirmar o modelo carregado.", 409)
            started = await asyncio.to_thread(self._manager.start, "bonsai", interactive=False)
            if not started:
                raise ContextModelError("O gerenciador recusou a inicialização.", 409)
            current = await self.status()
            if not current["models"]["bonsai"]["loaded"]:
                raise ContextModelError("O PrismML não confirmou o carregamento do Bonsai.")
            if current["models"]["qwen"]["loaded"]:
                await self._unload_qwen()
                current = await self.status()
                if current["models"]["qwen"]["loaded"]:
                    raise ContextModelError("O Qwen voltou a carregar durante a inicialização do Bonsai.", 409)
            return

        if current["models"]["bonsai"]["loaded"]:
            if not self._manager_owned("bonsai"):
                raise ContextModelError(
                    "O Bonsai ativo pertence a outro processo e foi mantido intacto.",
                    409,
                )
            stopped = await asyncio.to_thread(self._manager.stop, "bonsai")
            if not stopped:
                raise ContextModelError("O gerenciador não confirmou o encerramento do Bonsai.", 409)
            if not await self._wait_for_bonsai_unloaded():
                raise ContextModelError("O PrismML não confirmou o descarregamento do Bonsai.", 409)

        if current["other_ollama_models"]:
            raise ContextModelError(
                "Há outro modelo carregado no Ollama. Ele foi mantido ativo e o Qwen não foi iniciado.",
                409,
            )
        if load_qwen and not current["models"]["qwen"]["loaded"]:
            await self._load_qwen()

    async def prepare_ollama_inference(self) -> None:
        """Keep other Interaction Lab pages on Ollama without co-loading Bonsai."""
        if self._manager is None:
            return
        try:
            await self._select_model_locked("qwen")
        except ContextModelError as error:
            raise OllamaModelBusyError(str(error)) from error
        except Exception as error:
            raise OllamaModelBusyError("Não foi possível preparar o modelo local.") from error

    async def prepare_context_inference_locked(self, model: ContextModelId) -> None:
        if model != "bonsai":
            return
        self._loading_model = model
        try:
            await self._select_model_locked(model)
        except ContextModelError:
            raise
        except Exception as error:
            raise ContextModelError("Não foi possível preparar o modelo local.") from error
        finally:
            self._loading_model = None

    def _manager_owned(self, model: str) -> bool:
        state = self._manager._read_state()
        return state.get("version") == 1 and state.get("model") == model and state.get("owned") is True

    async def _unload_qwen(self) -> None:
        result = await self._ollama_json(
            "POST",
            "/api/generate",
            json={"model": QWEN_ID, "prompt": "", "stream": False, "keep_alive": 0},
            timeout=30,
        )
        if not isinstance(result, dict):
            raise ContextModelError("O Ollama não confirmou o descarregamento do Qwen.", 502)
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            active = await self._ollama_json("GET", "/api/ps", timeout=3)
            models = active.get("models", []) if isinstance(active, dict) else []
            if not any(
                isinstance(model, dict) and QWEN_ID in (model.get("name"), model.get("model"))
                for model in models
            ):
                return
            await asyncio.sleep(0.5)
        raise ContextModelError("O Ollama não confirmou que o Qwen foi descarregado.", 409)

    async def _load_qwen(self) -> None:
        result = await self._ollama_json(
            "POST",
            "/api/generate",
            json={
                "model": QWEN_ID,
                "prompt": "Say OK.",
                "stream": False,
                "think": False,
                "keep_alive": -1,
                "options": {"num_predict": 1},
            },
            timeout=self.timeout_seconds,
        )
        if not isinstance(result, dict):
            raise ContextModelError("O Ollama não conseguiu carregar o Qwen.", 502)
        deadline = time.monotonic() + min(self.timeout_seconds, 30.0)
        while time.monotonic() < deadline:
            active = await self._ollama_json("GET", "/api/ps", timeout=3)
            models = active.get("models", []) if isinstance(active, dict) else []
            if any(
                isinstance(model, dict) and QWEN_ID in (model.get("name"), model.get("model"))
                for model in models
            ):
                return
            await asyncio.sleep(0.5)
        raise ContextModelError("O Ollama não confirmou que o Qwen está carregado.", 504)

    async def _wait_for_bonsai_unloaded(self) -> bool:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            health = await self._get_json(self._bonsai_url + "/health", timeout=2)
            models = await self._get_json(self._bonsai_url + "/v1/models", timeout=2)
            if not isinstance(health, dict) and not isinstance(models, dict):
                return True
            await asyncio.sleep(0.5)
        return False

    async def _ollama_json(self, method: str, path: str, **kwargs: Any) -> dict[str, Any] | None:
        return await self._request_json(settings.ollama_base_url + path, method, **kwargs)

    async def _get_json(self, url: str, **kwargs: Any) -> dict[str, Any] | None:
        return await self._request_json(url, "GET", **kwargs)

    async def _request_json(self, url: str, method: str, **kwargs: Any) -> dict[str, Any] | None:
        try:
            response = await self._http.request(method, url, **kwargs)
            if not response.is_success:
                return None
            payload = response.json()
            return payload if isinstance(payload, dict) else None
        except (httpx.RequestError, ValueError):
            return None

    async def infer_bonsai(
        self,
        messages: list[dict[str, str]],
        options: dict[str, float | int],
    ) -> tuple[str, int | None, int | None, int | None, float]:
        health, models = await asyncio.gather(self._bonsai_json("/health"), self._bonsai_json("/v1/models"))
        if not isinstance(health, dict) or health.get("status") != "ok":
            raise ContextModelError("O Bonsai não está pronto para inferência.", 503)
        rows = models.get("data", []) if isinstance(models, dict) else []
        ids = [row["id"] for row in rows if isinstance(row, dict) and isinstance(row.get("id"), str)]
        if len(ids) != 1:
            raise ContextModelError("O servidor local não expôs um identificador único de modelo.", 502)

        started = time.perf_counter()
        try:
            response = await self._http.post(
                self._bonsai_url + "/v1/chat/completions",
                json={
                    "model": ids[0],
                    "messages": messages,
                    "stream": False,
                    "temperature": options["temperature"],
                    "seed": options["seed"],
                },
            )
        except httpx.TimeoutException as error:
            raise ContextModelError("O Bonsai não respondeu dentro do prazo configurado.", 504) from error
        except httpx.RequestError as error:
            raise ContextModelError("Não foi possível conectar ao servidor local.", 503) from error
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        if not response.is_success:
            raise ContextModelError("O servidor local respondeu com um erro de integração.", 502)
        try:
            payload = response.json()
        except ValueError as error:
            raise ContextModelError("O servidor local retornou uma resposta inválida.", 502) from error
        choices = payload.get("choices") if isinstance(payload, dict) else None
        message = choices[0].get("message") if isinstance(choices, list) and choices and isinstance(choices[0], dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str):
            raise ContextModelError("O servidor local não retornou o conteúdo da resposta.", 502)
        try:
            answer = _public_response(content)
        except OllamaResponseError as error:
            raise ContextModelError("O servidor local retornou uma resposta vazia.", 502) from error

        usage = payload.get("usage", {}) if isinstance(payload, dict) else {}
        prompt_tokens = _provider_count(usage.get("prompt_tokens")) if isinstance(usage, dict) else None
        completion_tokens = _provider_count(usage.get("completion_tokens")) if isinstance(usage, dict) else None
        total_tokens = _provider_count(usage.get("total_tokens")) if isinstance(usage, dict) else None
        return answer, prompt_tokens, completion_tokens, total_tokens, latency_ms


def _provider_count(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def bonsai_message_list(messages: list[Any]) -> list[dict[str, str]]:
    return [
        {
            "role": message.get("role") if isinstance(message, dict) else message.role,
            "content": message.get("content") if isinstance(message, dict) else message.content,
        }
        for message in messages
    ]
