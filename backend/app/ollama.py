import asyncio
from dataclasses import dataclass
import re
from typing import Any, Awaitable, Callable

import httpx


class OllamaError(Exception):
    """Base class for local Ollama integration errors."""


class OllamaUnavailableError(OllamaError):
    pass


class OllamaTimeoutError(OllamaError):
    pass


class OllamaResponseError(OllamaError):
    pass


class OllamaModelBusyError(OllamaError):
    pass


@dataclass(frozen=True)
class OllamaInference:
    response: str
    prompt_tokens: int | None
    completion_tokens: int | None
    total_duration_ns: int | None
    tool_calls: tuple["OllamaToolCall", ...] = ()


@dataclass(frozen=True)
class OllamaToolCall:
    name: str
    arguments: Any
    call_id: str | None = None


def _public_response(response: str, allow_empty: bool = False) -> str:
    segments = re.split(r"(</?think>)", response, flags=re.IGNORECASE)
    visible_segments: list[str] = []
    inside_thinking = False
    saw_opening_tag = False

    for segment in segments:
        tag = segment.lower()
        if tag == "<think>":
            if not saw_opening_tag:
                visible_segments.clear()
            saw_opening_tag = True
            inside_thinking = True
        elif tag == "</think>":
            if not saw_opening_tag:
                visible_segments.clear()
            inside_thinking = False
        elif not inside_thinking:
            visible_segments.append(segment)

    visible = "".join(visible_segments).strip()
    if not visible and not allow_empty:
        raise OllamaResponseError
    return visible


def _optional_count(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


class OllamaClient:
    def __init__(self, base_url: str, timeout_seconds: float) -> None:
        self._http = httpx.AsyncClient(
            base_url=base_url,
            timeout=httpx.Timeout(
                timeout_seconds,
                connect=min(timeout_seconds, 5.0),
                write=min(timeout_seconds, 10.0),
                pool=min(timeout_seconds, 5.0),
            ),
            trust_env=False,
        )
        # Ollama runs a single local model runner. Keep requests from separate
        # API routes from loading or scheduling a local runner concurrently.
        self._inference_lock = asyncio.Lock()
        self._before_inference: Callable[[], Awaitable[None]] | None = None

    @property
    def inference_lock(self) -> asyncio.Lock:
        return self._inference_lock

    def set_before_inference(self, callback: Callable[[], Awaitable[None]]) -> None:
        self._before_inference = callback

    async def _prepare_inference(self) -> None:
        callback = getattr(self, "_before_inference", None)
        if callback is not None:
            await callback()

    async def close(self) -> None:
        await self._http.aclose()

    async def model_names(self) -> list[str]:
        result = await self._request("GET", "/api/tags")
        models = result.get("models")
        if not isinstance(models, list):
            raise OllamaResponseError

        return [model["name"] for model in models if isinstance(model, dict) and isinstance(model.get("name"), str)]

    async def generate(
        self,
        model: str,
        prompt: str,
        system: str | None = None,
        options: dict[str, float | int] | None = None,
    ) -> OllamaInference:
        request: dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "think": False,
            "keep_alive": -1,
            "options": options or {},
        }
        if system is not None:
            request["system"] = system
        async with self._inference_lock:
            await self._prepare_inference()
            result = await self._request("POST", "/api/generate", json=request)
        response = result.get("response")
        if not isinstance(response, str):
            raise OllamaResponseError
        return OllamaInference(
            response=_public_response(response),
            prompt_tokens=_optional_count(result.get("prompt_eval_count")),
            completion_tokens=_optional_count(result.get("eval_count")),
            total_duration_ns=_optional_count(result.get("total_duration")),
        )

    async def chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        options: dict[str, float | int] | None = None,
        tools: list[dict[str, Any]] | None = None,
        format: dict[str, Any] | str | None = None,
    ) -> OllamaInference:
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": False,
            "think": False,
            "keep_alive": -1,
            "options": options or {},
        }
        if tools is not None:
            payload["tools"] = tools
        if format is not None:
            payload["format"] = format

        async with self._inference_lock:
            await self._prepare_inference()
            result = await self._request(
                "POST",
                "/api/chat",
                json=payload,
            )
        message = result.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise OllamaResponseError
        raw_tool_calls = message.get("tool_calls") or []
        if not isinstance(raw_tool_calls, list):
            raise OllamaResponseError

        tool_calls: list[OllamaToolCall] = []
        for call in raw_tool_calls:
            if not isinstance(call, dict) or not isinstance(call.get("function"), dict):
                raise OllamaResponseError
            function = call["function"]
            name = function.get("name")
            if not isinstance(name, str):
                raise OllamaResponseError
            call_id = call.get("id")
            tool_calls.append(
                OllamaToolCall(
                    name=name,
                    arguments=function.get("arguments", {}),
                    call_id=call_id if isinstance(call_id, str) else None,
                )
            )

        return OllamaInference(
            response=_public_response(message["content"], allow_empty=bool(tool_calls)),
            prompt_tokens=_optional_count(result.get("prompt_eval_count")),
            completion_tokens=_optional_count(result.get("eval_count")),
            total_duration_ns=_optional_count(result.get("total_duration")),
            tool_calls=tuple(tool_calls),
        )

    async def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        try:
            response = await self._http.request(method, path, **kwargs)
        except httpx.TimeoutException as error:
            raise OllamaTimeoutError from error
        except httpx.RequestError as error:
            raise OllamaUnavailableError from error

        if not response.is_success:
            raise OllamaResponseError

        try:
            data = response.json()
        except ValueError as error:
            raise OllamaResponseError from error

        if not isinstance(data, dict):
            raise OllamaResponseError
        return data
