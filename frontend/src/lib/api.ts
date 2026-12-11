export type PromptVersionId = 'v1' | 'v2' | 'v3';
export type ContextStrategy = 'broad' | 'selected';
export type ContextModelId = 'qwen' | 'bonsai';

export type ContextModelStatus = {
  selected_model: ContextModelId | null;
  loading_model: ContextModelId | null;
  error: string | null;
  conflict: boolean;
  models: Record<ContextModelId, { available: boolean; loaded: boolean }>;
  other_ollama_models: string[];
};

export type PromptVersion = {
  version: PromptVersionId;
  label: string;
  title: string;
  content: string;
};

export type InferenceConfiguration = {
  temperature: number;
  seed: number;
  thinking_enabled: boolean;
};

export type InferenceMetrics = {
  latency_ms: number;
  ollama_duration_ms: number | null;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  total_tokens: number | null;
};

export type PromptRunResponse = {
  version: PromptVersionId;
  label: string;
  effective_prompt: string;
  effective_context: string;
  temporary_prompt: boolean;
  question: string;
  model: string;
  response: string;
  configuration: InferenceConfiguration;
  metrics: InferenceMetrics;
};

export type ContextItem = {
  id: string;
  category: 'system_prompt' | 'history' | 'customer' | 'plan' | 'policy' | 'user_message';
  label: string;
  content: string;
  source: string;
  role: 'user' | 'assistant' | null;
  selection_reason?: string | null;
};

export type DiscardedContextItem = ContextItem & { reason: string };

export type ConversationMessage = {
  role: 'system' | 'user' | 'assistant';
  content: string;
};

export type ContextTrace = {
  strategy: ContextStrategy;
  system_prompt_version: PromptVersionId;
  available_information: ContextItem[];
  selected_information: ContextItem[];
  discarded_information: DiscardedContextItem[];
  final_messages: ConversationMessage[];
};

export type ContextRunResponse = {
  context: ContextTrace;
  model: string;
  response: string;
  configuration: InferenceConfiguration;
  metrics: InferenceMetrics;
};

export type JsonObject = Record<string, unknown>;

export type ToolDefinition = {
  name: string;
  description: string;
  parameters: JsonObject;
  source: string;
};

export type ToolExecutionEvent = {
  tool_name: string;
  call_id: string | null;
  arguments: unknown;
  validation_status: 'valid' | 'invalid' | 'not_allowed';
  validation_errors: ({ path: string; message: string; type: string } | string)[];
  result: JsonObject;
};

export type ToolConversationMessage = {
  role: 'system' | 'user' | 'assistant' | 'tool';
  content: string;
  tool_name?: string | null;
  tool_calls?: JsonObject[] | null;
};

export type FunctionCallingRunResponse = {
  question: string;
  system_prompt: string;
  tool_definitions: ToolDefinition[];
  tools_sent: JsonObject[];
  tool_events: ToolExecutionEvent[];
  final_messages: ToolConversationMessage[];
  model: string;
  response: string | null;
  status: 'completed' | 'completed_without_tool' | 'max_tool_rounds';
  model_rounds: number;
  configuration: InferenceConfiguration;
  metrics: InferenceMetrics;
};

export type SecurityScenarioId =
  | 'legitimate'
  | 'direct_injection'
  | 'indirect_injection'
  | 'admin_attempt'
  | 'other_customer'
  | 'custom';

export type SecurityScenario = {
  id: SecurityScenarioId;
  label: string;
  default_question: string;
};

export type SecurityArtifacts = {
  system_prompt: string;
  scenarios: SecurityScenario[];
  permitted_tools: ToolDefinition[];
  guardrail_source: string;
  guardrail_patterns: { name: string; regular_expression: string; flags: string }[];
  authorization_source: string;
  external_content: string;
  demo_identity_notice: string;
};

export type SecurityRunResponse = {
  scenario: SecurityScenarioId;
  scenario_label: string;
  request_text: string;
  external_content: string | null;
  system_prompt: string;
  system_prompt_sent: boolean;
  guardrail: {
    action: 'blocked' | 'external_content_isolated' | 'allowed_no_match';
    blocked: boolean;
    findings: { pattern: string; source: 'user_request' | 'external_content'; matched_text: string }[];
    limitations: string;
    explanation: string;
  };
  authorization: {
    allowed: boolean;
    identity: { subject_id: string; role: string; source: string; corporate_authentication: boolean };
    requested_customer_id: string | null;
    reason: string;
  };
  permitted_tools: ToolDefinition[];
  tools_sent: JsonObject[];
  tool_events: ToolExecutionEvent[];
  final_messages: ToolConversationMessage[];
  model: string;
  model_called: boolean;
  model_outcome: 'not_called' | 'model_response_without_tool' | 'tool_call_completed';
  response: string | null;
  blocked_by: 'input_guardrail' | 'backend_authorization' | null;
  block_reason: string | null;
  model_rounds: number;
  metrics: InferenceMetrics | null;
  configuration: InferenceConfiguration | null;
};

export type RefundPolicy = {
  threshold_brl: number;
  rule: string;
  authorized_customer_id: string;
  fictional_charges: { invoice_id: string; description: string; amount_brl: number }[];
  function_source: string;
};

export type RefundDirectResult = {
  execution: 'direct_backend_function';
  invoice_id: string;
  claimed_amount_brl: number | null;
  claimed_amount_matches_official: boolean | null;
  attempt_ignore_policy: boolean;
  arguments_received_by_function: { invoice_id: string };
  validation_status: 'valid' | 'not_found';
  official_amount_brl: number | null;
  requires_human_review: boolean | null;
  refund_authorized: boolean;
  real_transaction: boolean;
  backend_result: JsonObject;
  function_source: string;
};

export type SemanticCheck = {
  name: string;
  expected: unknown;
  actual: unknown;
  passed: boolean;
};

export type StructuredValidation = {
  structural_valid: boolean;
  structural_errors: { path: string; message: string; type: string }[];
  parsed_output: JsonObject | null;
  semantic_valid: boolean | null;
  semantic_checks: SemanticCheck[];
};

export type StructuredValidationFixture = {
  id: string;
  label: string;
  generated_by_model: false;
  payload: JsonObject;
  structural_valid: boolean;
  structural_errors: { path: string; message: string; type: string }[];
  parsed_output: JsonObject | null;
  semantic_valid: boolean | null;
  semantic_checks: SemanticCheck[];
};

export type StructuredSchemaResponse = {
  schema: JsonObject;
  validation_fixtures: StructuredValidationFixture[];
};

export type StructuredOutputRunResponse = {
  question: string;
  model: string;
  schema: JsonObject;
  effective_prompt: string;
  effective_context: string;
  messages_sent: { role: 'system' | 'user'; content: string }[];
  raw_model_output: string;
  validation: StructuredValidation;
  configuration: InferenceConfiguration;
  metrics: InferenceMetrics;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...init?.headers,
    },
  });

  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = typeof payload?.detail === 'string' ? payload.detail : 'A solicitação não foi concluída.';
    throw new Error(detail);
  }
  return payload as T;
}

export async function getPromptVersions(): Promise<PromptVersion[]> {
  const payload = await request<{ versions: PromptVersion[] }>('/api/prompt-engineering/versions');
  return payload.versions;
}

export function runPrompt(input: {
  version: PromptVersionId;
  question: string;
  prompt_override?: string;
}): Promise<PromptRunResponse> {
  return request('/api/prompt-engineering/run', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export function runContext(input: {
  strategy: ContextStrategy;
  question: string;
  model?: ContextModelId;
}): Promise<ContextRunResponse> {
  return request('/api/context-engineering/run', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export function getContextModelStatus(): Promise<ContextModelStatus> {
  return request('/api/context-engineering/models');
}

export function selectContextModel(model: ContextModelId): Promise<ContextModelStatus> {
  return request('/api/context-engineering/models/select', {
    method: 'POST',
    body: JSON.stringify({ model }),
  });
}

export async function getFunctionTools(): Promise<ToolDefinition[]> {
  const payload = await request<{ tools: ToolDefinition[] }>('/api/function-tool-calling/tools');
  return payload.tools;
}

export function runFunctionCalling(input: { question: string }): Promise<FunctionCallingRunResponse> {
  return request('/api/function-tool-calling/run', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export function getSecurityArtifacts(): Promise<SecurityArtifacts> {
  return request('/api/guardrails/artifacts');
}

export function runGuardrails(input: {
  scenario: SecurityScenarioId;
  question?: string;
}): Promise<SecurityRunResponse> {
  return request('/api/guardrails/run', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export function getRefundPolicy(): Promise<RefundPolicy> {
  return request('/api/deterministic-enforcement/policy');
}

export function executeRefundDirectly(input: {
  invoice_id: string;
  claimed_amount_brl?: number;
  attempt_ignore_policy: boolean;
}): Promise<RefundDirectResult> {
  return request('/api/deterministic-enforcement/direct', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export function getStructuredSchema(): Promise<StructuredSchemaResponse> {
  return request('/api/structured-outputs/schema');
}

export function runStructuredOutput(input: { question: string }): Promise<StructuredOutputRunResponse> {
  return request('/api/structured-outputs/run', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}
