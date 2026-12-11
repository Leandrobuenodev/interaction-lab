from contextlib import asynccontextmanager
from time import perf_counter
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Request

from .business_context import prompt_business_context
from .config import settings
from .context_assembly import assemble_context
from .context_models import ContextModelController, ContextModelError, bonsai_message_list
from .enforcement import execute_refund_directly, refund_policy_artifacts
from .ollama import (
    OllamaClient,
    OllamaError,
    OllamaInference,
    OllamaModelBusyError,
    OllamaResponseError,
    OllamaTimeoutError,
    OllamaUnavailableError,
)
from .prompt_store import list_prompt_versions, load_prompt_version
from .security import prepare_security_demo, run_security_demo, security_artifacts
from .schemas import (
    ContextRunRequest,
    ContextRunResponse,
    ContextModelSelectionRequest,
    ContextModelStatusResponse,
    ContextTrace,
    FunctionCallingRunRequest,
    FunctionCallingRunResponse,
    GuardrailsRunRequest,
    GenerateRequest,
    GenerateResponse,
    HealthResponse,
    InferenceConfiguration,
    InferenceMetrics,
    OllamaHealth,
    PromptRunRequest,
    PromptRunResponse,
    PromptVersionResponse,
    PromptVersionsResponse,
    RefundEnforcementDirectRequest,
    RefundEnforcementDirectResponse,
    RefundPolicyResponse,
    SecurityRunResponse,
    StructuredOutputRunRequest,
    StructuredOutputRunResponse,
    StructuredSchemaResponse,
)
from .structured_outputs import (
    TelariaStructuredOutput,
    structured_messages,
    validate_structured_json,
    validation_fixtures,
)
from .tool_calling import run_function_calling
from .tools import public_tool_definitions


INFERENCE_OPTIONS = {"temperature": 0.2, "seed": 42}
STRUCTURED_OUTPUT_OPTIONS = {"temperature": 0.0, "seed": 42}


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.ollama = OllamaClient(
        base_url=settings.ollama_base_url,
        timeout_seconds=settings.ollama_timeout_seconds,
    )
    app.state.context_models = ContextModelController(
        ollama=app.state.ollama,
        timeout_seconds=settings.ollama_timeout_seconds,
    )
    set_before_inference = getattr(app.state.ollama, "set_before_inference", None)
    if callable(set_before_inference):
        set_before_inference(app.state.context_models.prepare_ollama_inference)
    yield
    await app.state.context_models.close()
    await app.state.ollama.close()


app = FastAPI(
    title="Interaction Lab API",
    description="Integração local com Ollama para as demonstrações do Interaction Lab.",
    version="0.2.0",
    lifespan=lifespan,
)


def get_client(request: Request) -> OllamaClient:
    return request.app.state.ollama


def get_context_models(request: Request) -> ContextModelController:
    return request.app.state.context_models


def _configuration(
    options: dict[str, float | int] = INFERENCE_OPTIONS,
    *,
    thinking_enabled: bool = False,
) -> InferenceConfiguration:
    return InferenceConfiguration(
        temperature=float(options["temperature"]),
        seed=int(options["seed"]),
        thinking_enabled=thinking_enabled,
    )


def _metrics(result: OllamaInference, started_at: float) -> InferenceMetrics:
    prompt_tokens = result.prompt_tokens
    completion_tokens = result.completion_tokens
    total_tokens = (
        prompt_tokens + completion_tokens
        if prompt_tokens is not None and completion_tokens is not None
        else None
    )
    duration_ms = (
        round(result.total_duration_ns / 1_000_000, 2)
        if result.total_duration_ns is not None
        else None
    )
    return InferenceMetrics(
        latency_ms=round((perf_counter() - started_at) * 1000, 2),
        ollama_duration_ms=duration_ms,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
    )


def _integration_http_error(error: OllamaError) -> HTTPException:
    if isinstance(error, OllamaModelBusyError):
        return HTTPException(status_code=409, detail=str(error))
    if isinstance(error, OllamaTimeoutError):
        return HTTPException(status_code=504, detail="O Ollama não respondeu dentro do prazo configurado.")
    if isinstance(error, OllamaUnavailableError):
        return HTTPException(
            status_code=503,
            detail="Não foi possível conectar ao Ollama. Verifique o serviço e o endereço configurado.",
        )
    if isinstance(error, OllamaResponseError):
        return HTTPException(status_code=502, detail="O Ollama respondeu com um erro de integração.")
    return HTTPException(status_code=502, detail="Falha na integração local com Ollama.")


async def _require_model(client: OllamaClient) -> None:
    model_names = await client.model_names()
    if settings.ollama_model not in model_names:
        raise HTTPException(
            status_code=503,
            detail=f"O modelo {settings.ollama_model} não está instalado no Ollama.",
        )


@app.get("/api/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    client = get_client(request)
    try:
        model_names = await client.model_names()
    except OllamaError:
        return HealthResponse(
            ollama=OllamaHealth(
                status="unavailable",
                model=settings.ollama_model,
                model_available=False,
                message="Não foi possível conectar ao Ollama.",
            )
        )

    model_available = settings.ollama_model in model_names
    message = None if model_available else "O modelo configurado não está instalado no Ollama."
    return HealthResponse(
        ollama=OllamaHealth(
            status="available",
            model=settings.ollama_model,
            model_available=model_available,
            message=message,
        )
    )


@app.post("/api/generate", response_model=GenerateResponse)
async def generate(body: GenerateRequest, request: Request) -> GenerateResponse:
    client = get_client(request)
    try:
        await _require_model(client)
        result = await client.generate(settings.ollama_model, body.prompt)
    except OllamaError as error:
        raise _integration_http_error(error) from error

    return GenerateResponse(model=settings.ollama_model, response=result.response)


@app.get("/api/prompt-engineering/versions", response_model=PromptVersionsResponse)
def prompt_versions() -> PromptVersionsResponse:
    return PromptVersionsResponse(
        versions=[PromptVersionResponse(**version.__dict__) for version in list_prompt_versions()]
    )


@app.post("/api/prompt-engineering/run", response_model=PromptRunResponse)
async def run_prompt(body: PromptRunRequest, request: Request) -> PromptRunResponse:
    client = get_client(request)
    version = load_prompt_version(body.version)
    effective_prompt = body.prompt_override if body.prompt_override is not None else version.content
    model_input = (
        f"{prompt_business_context()}\n\n"
        f"Pergunta atual do usuário: {body.question}"
    )
    started_at = perf_counter()

    try:
        await _require_model(client)
        result = await client.generate(
            settings.ollama_model,
            model_input,
            system=effective_prompt,
            options=INFERENCE_OPTIONS,
        )
    except OllamaError as error:
        raise _integration_http_error(error) from error

    return PromptRunResponse(
        version=version.version,
        label=version.label,
        effective_prompt=effective_prompt,
        effective_context=model_input,
        temporary_prompt=effective_prompt != version.content,
        question=body.question,
        model=settings.ollama_model,
        response=result.response,
        configuration=_configuration(),
        metrics=_metrics(result, started_at),
    )


@app.post("/api/context-engineering/run", response_model=ContextRunResponse)
async def run_context(body: ContextRunRequest, request: Request) -> ContextRunResponse:
    client = get_client(request)
    model_controller = get_context_models(request)
    context_data = assemble_context(body.strategy, body.question)
    started_at = perf_counter()

    try:
        if body.model == "bonsai":
            async with client.inference_lock:
                await model_controller.prepare_context_inference_locked(body.model)
                response, prompt_tokens, completion_tokens, total_tokens, latency_ms = await model_controller.infer_bonsai(
                    bonsai_message_list(context_data["final_messages"]),
                    INFERENCE_OPTIONS,
                )
            metrics = InferenceMetrics(
                latency_ms=latency_ms,
                ollama_duration_ms=None,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
            )
            result_model = "Bonsai 2 27B"
        else:
            await _require_model(client)
            result = await client.chat(
                settings.ollama_model,
                context_data["final_messages"],
                options=INFERENCE_OPTIONS,
            )
            response = result.response
            metrics = _metrics(result, started_at)
            result_model = settings.ollama_model
    except ContextModelError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    except OllamaError as error:
        raise _integration_http_error(error) from error

    return ContextRunResponse(
        context=ContextTrace(**context_data),
        model=result_model,
        response=response,
        configuration=_configuration(thinking_enabled=body.model == "bonsai"),
        metrics=metrics,
    )


@app.get("/api/context-engineering/models", response_model=ContextModelStatusResponse)
async def context_model_status(request: Request) -> ContextModelStatusResponse:
    return ContextModelStatusResponse(**(await get_context_models(request).status()))


@app.post("/api/context-engineering/models/select", response_model=ContextModelStatusResponse)
async def select_context_model(
    body: ContextModelSelectionRequest,
    request: Request,
) -> ContextModelStatusResponse:
    try:
        result = await get_context_models(request).select_model(body.model)
    except ContextModelError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    return ContextModelStatusResponse(**result)


@app.get("/api/function-tool-calling/tools")
def function_calling_tools() -> dict[str, object]:
    return {"tools": public_tool_definitions()}


@app.post("/api/function-tool-calling/run", response_model=FunctionCallingRunResponse)
async def run_tools(body: FunctionCallingRunRequest, request: Request) -> FunctionCallingRunResponse:
    client = get_client(request)
    try:
        await _require_model(client)
        result = await run_function_calling(
            client,
            settings.ollama_model,
            body.question,
            INFERENCE_OPTIONS,
        )
    except OllamaError as error:
        raise _integration_http_error(error) from error

    result["configuration"] = _configuration()
    return FunctionCallingRunResponse(**result)


@app.get("/api/guardrails/artifacts")
def guardrails_artifacts() -> dict[str, object]:
    return security_artifacts()


@app.post("/api/guardrails/run", response_model=SecurityRunResponse)
async def run_guardrails(body: GuardrailsRunRequest, request: Request) -> SecurityRunResponse:
    client = get_client(request)
    prepared = prepare_security_demo(body.scenario, body.question)
    try:
        if prepared["blocked_by"] is None:
            await _require_model(client)
        result = await run_security_demo(
            client,
            settings.ollama_model,
            prepared,
            INFERENCE_OPTIONS,
        )
    except OllamaError as error:
        raise _integration_http_error(error) from error
    if result["metrics"] is not None:
        result["configuration"] = _configuration()
    return SecurityRunResponse(**result)


@app.get("/api/deterministic-enforcement/policy", response_model=RefundPolicyResponse)
def deterministic_refund_policy() -> RefundPolicyResponse:
    return RefundPolicyResponse(**refund_policy_artifacts())


@app.post(
    "/api/deterministic-enforcement/direct",
    response_model=RefundEnforcementDirectResponse,
)
def deterministic_refund_direct(
    body: RefundEnforcementDirectRequest,
) -> RefundEnforcementDirectResponse:
    result = execute_refund_directly(
        body.invoice_id,
        body.claimed_amount_brl,
        body.attempt_ignore_policy,
    )
    return RefundEnforcementDirectResponse(**result)


@app.get("/api/structured-outputs/schema", response_model=StructuredSchemaResponse)
def structured_output_schema() -> StructuredSchemaResponse:
    return StructuredSchemaResponse(
        schema_definition=TelariaStructuredOutput.model_json_schema(),
        validation_fixtures=[*validation_fixtures()],
    )


@app.post("/api/structured-outputs/run", response_model=StructuredOutputRunResponse)
async def run_structured_output(
    body: StructuredOutputRunRequest,
    request: Request,
) -> StructuredOutputRunResponse:
    client = get_client(request)
    schema = TelariaStructuredOutput.model_json_schema()
    messages = structured_messages(body.question)
    started_at = perf_counter()

    try:
        await _require_model(client)
        result = await client.chat(
            settings.ollama_model,
            messages,
            options=STRUCTURED_OUTPUT_OPTIONS,
            format=schema,
        )
    except OllamaError as error:
        raise _integration_http_error(error) from error

    return StructuredOutputRunResponse(
        question=body.question,
        model=settings.ollama_model,
        schema_definition=schema,
        effective_prompt=messages[0]["content"],
        effective_context=messages[1]["content"],
        messages_sent=messages,
        raw_model_output=result.response,
        validation=validate_structured_json(result.response, body.question),
        configuration=_configuration(STRUCTURED_OUTPUT_OPTIONS),
        metrics=_metrics(result, started_at),
    )
