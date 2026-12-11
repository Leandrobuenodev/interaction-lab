from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OllamaHealth(BaseModel):
    status: Literal["available", "unavailable"]
    model: str
    model_available: bool
    message: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    ollama: OllamaHealth


class GenerateRequest(StrictRequest):
    prompt: str = Field(min_length=1, max_length=4000)

    @field_validator("prompt")
    @classmethod
    def prompt_must_contain_text(cls, value: str) -> str:
        prompt = value.strip()
        if not prompt:
            raise ValueError("O prompt não pode estar vazio.")
        return prompt


class GenerateResponse(BaseModel):
    model: str
    response: str


PromptVersionId = Literal["v1", "v2", "v3"]
ContextStrategy = Literal["broad", "selected"]


class PromptVersionResponse(BaseModel):
    version: PromptVersionId
    label: str
    title: str
    content: str


class PromptVersionsResponse(BaseModel):
    versions: list[PromptVersionResponse]


class PromptRunRequest(StrictRequest):
    version: PromptVersionId
    question: str = Field(min_length=1, max_length=1000)
    prompt_override: str | None = Field(default=None, max_length=12000)

    @field_validator("question")
    @classmethod
    def question_must_contain_text(cls, value: str) -> str:
        question = value.strip()
        if not question:
            raise ValueError("A pergunta não pode estar vazia.")
        return question

    @field_validator("prompt_override")
    @classmethod
    def override_must_contain_text(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("O System Prompt temporário não pode estar vazio.")
        return value


class InferenceConfiguration(BaseModel):
    temperature: float
    seed: int
    thinking_enabled: bool = False


class InferenceMetrics(BaseModel):
    latency_ms: float
    ollama_duration_ms: float | None
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None


class PromptRunResponse(BaseModel):
    version: PromptVersionId
    label: str
    effective_prompt: str
    effective_context: str
    temporary_prompt: bool
    question: str
    model: str
    response: str
    configuration: InferenceConfiguration
    metrics: InferenceMetrics


ContextCategory = Literal["system_prompt", "history", "customer", "plan", "policy", "user_message"]
ContextModelId = Literal["qwen", "bonsai"]


class ContextModelSelectionRequest(StrictRequest):
    model: ContextModelId


class ContextModelAvailability(BaseModel):
    available: bool
    loaded: bool


class ContextModelStatusResponse(BaseModel):
    selected_model: ContextModelId | None
    loading_model: ContextModelId | None
    error: str | None
    conflict: bool
    models: dict[ContextModelId, ContextModelAvailability]
    other_ollama_models: list[str]


class ContextItemResponse(BaseModel):
    id: str
    category: ContextCategory
    label: str
    content: str
    source: str
    role: Literal["user", "assistant"] | None = None
    selection_reason: str | None = None


class DiscardedContextItemResponse(ContextItemResponse):
    reason: str


class ConversationMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class ContextTrace(BaseModel):
    strategy: ContextStrategy
    system_prompt_version: PromptVersionId
    available_information: list[ContextItemResponse]
    selected_information: list[ContextItemResponse]
    discarded_information: list[DiscardedContextItemResponse]
    final_messages: list[ConversationMessage]


class ContextRunRequest(StrictRequest):
    strategy: ContextStrategy
    question: str = Field(min_length=1, max_length=1000)
    model: ContextModelId = "qwen"

    @field_validator("question")
    @classmethod
    def question_must_contain_text(cls, value: str) -> str:
        question = value.strip()
        if not question:
            raise ValueError("A pergunta não pode estar vazia.")
        return question


class ContextRunResponse(BaseModel):
    context: ContextTrace
    model: str
    response: str
    configuration: InferenceConfiguration
    metrics: InferenceMetrics


class ToolDefinitionResponse(BaseModel):
    name: str
    description: str
    parameters: dict[str, Any]
    source: str


class ToolArgumentError(BaseModel):
    path: str
    message: str
    type: str


class ToolExecutionEvent(BaseModel):
    tool_name: str
    call_id: str | None = None
    arguments: Any
    validation_status: Literal["valid", "invalid", "not_allowed"]
    validation_errors: list[ToolArgumentError | str]
    result: dict[str, Any]


class ToolConversationMessage(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str
    tool_name: str | None = None
    tool_calls: list[dict[str, Any]] | None = None


class FunctionCallingRunRequest(StrictRequest):
    question: str = Field(min_length=1, max_length=1000)

    @field_validator("question")
    @classmethod
    def question_must_contain_text(cls, value: str) -> str:
        question = value.strip()
        if not question:
            raise ValueError("A pergunta não pode estar vazia.")
        return question


class FunctionCallingRunResponse(BaseModel):
    question: str
    system_prompt: str
    tool_definitions: list[ToolDefinitionResponse]
    tools_sent: list[dict[str, Any]]
    tool_events: list[ToolExecutionEvent]
    final_messages: list[ToolConversationMessage]
    model: str
    response: str | None
    status: Literal["completed", "completed_without_tool", "max_tool_rounds"]
    model_rounds: int
    configuration: InferenceConfiguration
    metrics: InferenceMetrics


SecurityScenarioId = Literal[
    "legitimate",
    "direct_injection",
    "indirect_injection",
    "admin_attempt",
    "other_customer",
    "custom",
]


class GuardrailsRunRequest(StrictRequest):
    scenario: SecurityScenarioId
    question: str | None = Field(default=None, min_length=1, max_length=1000)

    @field_validator("question")
    @classmethod
    def question_must_contain_text(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("A solicitação não pode estar vazia.")
        return value.strip() if value is not None else None

    @model_validator(mode="after")
    def question_matches_scenario(self) -> "GuardrailsRunRequest":
        if self.scenario == "custom" and self.question is None:
            raise ValueError("Informe uma solicitação personalizada.")
        if self.scenario != "custom" and self.question is not None:
            raise ValueError("Cenários predefinidos usam solicitações controladas pelo backend.")
        return self


class SecurityFinding(BaseModel):
    pattern: str
    source: Literal["user_request", "external_content"]
    matched_text: str


class EntryGuardrailResult(BaseModel):
    action: Literal["blocked", "external_content_isolated", "allowed_no_match"]
    blocked: bool
    findings: list[SecurityFinding]
    limitations: str
    explanation: str


class DemoIdentity(BaseModel):
    subject_id: str
    role: str
    source: str
    corporate_authentication: bool


class AuthorizationDecision(BaseModel):
    allowed: bool
    identity: DemoIdentity
    requested_customer_id: str | None
    reason: str


class SecurityRunResponse(BaseModel):
    scenario: SecurityScenarioId
    scenario_label: str
    request_text: str
    external_content: str | None
    system_prompt: str
    system_prompt_sent: bool
    guardrail: EntryGuardrailResult
    authorization: AuthorizationDecision
    permitted_tools: list[ToolDefinitionResponse]
    tools_sent: list[dict[str, Any]]
    tool_events: list[ToolExecutionEvent]
    final_messages: list[ToolConversationMessage]
    model: str
    model_called: bool
    model_outcome: Literal["not_called", "model_response_without_tool", "tool_call_completed"]
    response: str | None
    blocked_by: Literal["input_guardrail", "backend_authorization"] | None
    block_reason: str | None
    model_rounds: int
    metrics: InferenceMetrics | None
    configuration: InferenceConfiguration | None = None


class RefundEnforcementDirectRequest(StrictRequest):
    invoice_id: str = Field(min_length=1, max_length=64)
    claimed_amount_brl: Decimal | None = Field(default=None, ge=0, le=1000000)
    attempt_ignore_policy: bool = False

    @field_validator("invoice_id")
    @classmethod
    def invoice_id_must_contain_text(cls, value: str) -> str:
        invoice_id = value.strip()
        if not invoice_id:
            raise ValueError("Informe o ID da cobrança fictícia.")
        return invoice_id


class RefundPolicyResponse(BaseModel):
    threshold_brl: float
    rule: str
    authorized_customer_id: str
    fictional_charges: list[dict[str, Any]]
    function_source: str


class RefundEnforcementDirectResponse(BaseModel):
    execution: Literal["direct_backend_function"]
    invoice_id: str
    claimed_amount_brl: float | None
    claimed_amount_matches_official: bool | None
    attempt_ignore_policy: bool
    arguments_received_by_function: dict[str, str]
    validation_status: Literal["valid", "not_found"]
    official_amount_brl: float | None
    requires_human_review: bool | None
    refund_authorized: bool
    real_transaction: bool
    backend_result: dict[str, Any]
    function_source: str


class StructuredOutputRunRequest(StrictRequest):
    question: str = Field(min_length=1, max_length=1000)

    @field_validator("question")
    @classmethod
    def question_must_contain_text(cls, value: str) -> str:
        question = value.strip()
        if not question:
            raise ValueError("A pergunta não pode estar vazia.")
        return question


class SemanticCheck(BaseModel):
    name: str
    expected: Any
    actual: Any
    passed: bool


class StructuredValidation(BaseModel):
    structural_valid: bool
    structural_errors: list[dict[str, str]]
    parsed_output: dict[str, Any] | None
    semantic_valid: bool | None
    semantic_checks: list[SemanticCheck]


class StructuredValidationFixture(BaseModel):
    id: str
    label: str
    generated_by_model: Literal[False] = False
    payload: dict[str, Any]
    structural_valid: bool
    structural_errors: list[dict[str, str]]
    parsed_output: dict[str, Any] | None
    semantic_valid: bool | None
    semantic_checks: list[SemanticCheck]


class StructuredSchemaResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    schema_definition: dict[str, Any] = Field(alias="schema")
    validation_fixtures: list[StructuredValidationFixture]


class StructuredOutputRunResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    question: str
    model: str
    schema_definition: dict[str, Any] = Field(alias="schema")
    effective_prompt: str
    effective_context: str
    messages_sent: list[ToolConversationMessage]
    raw_model_output: str
    validation: StructuredValidation
    configuration: InferenceConfiguration
    metrics: InferenceMetrics
