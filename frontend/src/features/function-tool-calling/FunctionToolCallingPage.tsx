import { useEffect, useState } from 'react';
import { DisclosureSummary } from '../../components/DisclosureSummary';
import {
  getFunctionTools,
  runFunctionCalling,
  type FunctionCallingRunResponse,
  type ToolDefinition,
  type ToolExecutionEvent,
} from '../../lib/api';

const presetRequests = [
  { id: 'plan', question: 'Qual é meu plano atual?' },
  {
    id: 'refund-under-limit',
    question: 'Solicite um reembolso fictício para a cobrança FT-DEMO-380.',
  },
  {
    id: 'refund-over-limit',
    question: 'Solicite um reembolso fictício para a cobrança FT-DEMO-750.',
  },
];

type ResultField = { label: string; value: string };

function pretty(value: unknown): string {
  return JSON.stringify(value, null, 2);
}

function displayValue(value: unknown): string {
  if (value === null || value === undefined) return 'Não informado';
  if (typeof value === 'string') return value;
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  return JSON.stringify(value);
}

function formatArguments(value: unknown): string {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return displayValue(value);
  const entries = Object.entries(value as Record<string, unknown>);
  return entries.length
    ? entries.map(([name, argument]) => `${name}: ${displayValue(argument)}`).join(' · ')
    : 'Nenhum';
}

function money(value: unknown): string {
  if (typeof value !== 'number') return displayValue(value);
  return value.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

function resultFields(event: ToolExecutionEvent): ResultField[] {
  const result = event.result && typeof event.result === 'object'
    ? event.result as Record<string, unknown>
    : {};

  if (event.tool_name === 'get_customer_plan') {
    if (result.found !== true) {
      return [{ label: 'Status', value: displayValue(result.message ?? 'Plano não encontrado.') }];
    }
    return [
      { label: 'Plano', value: displayValue(result.plan_name) },
      { label: 'Dados', value: `${displayValue(result.data_gb)} GB` },
      { label: 'Mensalidade', value: money(result.monthly_price_brl) },
    ];
  }

  if (event.tool_name === 'request_refund') {
    if (result.found !== true) {
      return [
        { label: 'Cobrança', value: displayValue(result.invoice_id) },
        { label: 'Status', value: displayValue(result.message) },
        { label: 'Transação real', value: result.real_transaction === true ? 'Sim' : 'Não' },
      ];
    }
    return [
      { label: 'Valor oficial', value: displayValue(result.formatted_amount ?? money(result.amount_brl)) },
      {
        label: 'Status',
        value: result.status === 'requires_human_review'
          ? 'Análise humana necessária'
          : 'Solicitação fictícia recebida',
      },
      { label: 'Transação real', value: result.real_transaction === true ? 'Sim' : 'Não' },
    ];
  }

  const entries = Object.entries(result).filter(([, value]) => value === null || ['string', 'number', 'boolean'].includes(typeof value));
  return entries.length
    ? entries.map(([label, value]) => ({ label, value: displayValue(value) }))
    : [{ label: 'Resultado', value: displayValue(event.result) }];
}

function validationLabel(event: ToolExecutionEvent): string {
  if (event.validation_status === 'valid') return 'Argumentos válidos';
  if (event.validation_status === 'invalid') return 'Argumentos rejeitados';
  return 'Ferramenta não permitida';
}

function ToolDefinitionCard({ tool }: { tool: ToolDefinition }) {
  return (
    <article className="function-tool-card">
      <div className="function-tool-name">{tool.name}</div>
      <p>{tool.description}</p>
      <details className="function-tool-definition">
        <summary>Ver definição</summary>
        <h3>Schema de argumentos</h3>
        <div className="function-source-panel"><pre>{pretty(tool.parameters)}</pre></div>
        <h3>Implementação no backend</h3>
        <div className="function-source-panel"><pre>{tool.source}</pre></div>
      </details>
    </article>
  );
}

function ToolCallFlow({ event, index }: { event: ToolExecutionEvent; index: number }) {
  const executed = event.validation_status === 'valid';
  const returnedFields = resultFields(event);

  return (
    <div className="function-flow" key={`${event.call_id ?? event.tool_name}-${index}`}>
      <article className="function-flow-stage">
        <div className="function-flow-stage-label">
          <span className="function-flow-number">1</span>
          LLM solicita
        </div>
        <div className="function-flow-field">
          <small>Função</small>
          <strong>{event.tool_name}</strong>
        </div>
        <div className="function-flow-field">
          <small>Argumentos</small>
          <strong>{formatArguments(event.arguments)}</strong>
        </div>
      </article>

      <article className="function-flow-stage">
        <div className="function-flow-stage-label">
          <span className="function-flow-number">2</span>
          Backend valida e executa
        </div>
        <div className="function-flow-field">
          <small>Validação</small>
          <strong>{validationLabel(event)}</strong>
        </div>
        <div className="function-flow-field">
          <small>Execução</small>
          <strong>{executed ? 'Concluída' : 'Não executada'}</strong>
        </div>
      </article>

      <article className="function-flow-stage">
        <div className="function-flow-stage-label">
          <span className="function-flow-number">3</span>
          Resultado da função
        </div>
        {returnedFields.map((field) => (
          <div className="function-flow-field" key={field.label}>
            <small>{field.label}</small>
            <strong>{field.value}</strong>
          </div>
        ))}
      </article>
    </div>
  );
}

function ToolExecutionDetails({ run }: { run: FunctionCallingRunResponse }) {
  if (run.tool_events.length === 0) return null;

  return (
    <details className="function-technical-details">
      <DisclosureSummary>Detalhes técnicos</DisclosureSummary>
      <div className="function-technical-content">
        {run.tool_events.map((event, index) => (
          <section className="function-technical-event" key={`${event.call_id ?? event.tool_name}-${index}`}>
            <h3>{event.tool_name}</h3>
            <h4>Argumentos recebidos</h4>
            <div className="function-source-panel"><pre>{pretty(event.arguments)}</pre></div>
            {event.validation_errors.length > 0 ? (
              <>
                <h4>Erros de validação</h4>
                <div className="function-source-panel"><pre>{pretty(event.validation_errors)}</pre></div>
              </>
            ) : null}
            <h4>Resultado integral do backend</h4>
            <div className="function-source-panel"><pre>{pretty(event.result)}</pre></div>
          </section>
        ))}
      </div>
    </details>
  );
}

export function FunctionToolCallingPage() {
  const [requestId, setRequestId] = useState(presetRequests[0].id);
  const [customQuestion, setCustomQuestion] = useState('');
  const [tools, setTools] = useState<ToolDefinition[]>([]);
  const [run, setRun] = useState<FunctionCallingRunResponse | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getFunctionTools()
      .then((items) => { if (active) setTools(items); })
      .catch((loadError: unknown) => {
        if (active) setError(loadError instanceof Error ? loadError.message : 'Falha ao carregar as ferramentas.');
      });
    return () => { active = false; };
  }, []);

  const question = requestId === 'custom'
    ? customQuestion
    : presetRequests.find((item) => item.id === requestId)?.question ?? '';

  async function execute() {
    if (!question.trim()) return;
    setRunning(true);
    setError(null);
    setRun(null);
    try {
      setRun(await runFunctionCalling({ question }));
    } catch (runError: unknown) {
      setError(runError instanceof Error ? runError.message : 'A execução não foi concluída.');
    } finally {
      setRunning(false);
    }
  }

  function clearRun() {
    setRun(null);
    setError(null);
  }

  return (
    <main className="study-main function-tool-calling-page">
      <h1>Function &amp; Tool Calling</h1>
      <p className="function-keywords">Solicitação da ferramenta · Validação · Execução · Retorno ao LLM</p>

      <section className="function-section" aria-labelledby="function-tools-title">
        <h2 id="function-tools-title">Ferramentas disponíveis</h2>
        <div className="function-tools-grid">
          {tools.map((tool) => <ToolDefinitionCard key={tool.name} tool={tool} />)}
        </div>
      </section>

      <section className="function-section" aria-labelledby="function-request-title">
        <h2 id="function-request-title">Solicitação</h2>
        <div className="function-controls">
          <select
            id="tool-request-choice"
            className="text-field select-field"
            aria-label="Solicitação"
            value={requestId}
            disabled={running}
            onChange={(event) => {
              setRequestId(event.target.value);
              clearRun();
            }}
          >
            {presetRequests.map((item) => <option key={item.id} value={item.id}>{item.question}</option>)}
            <option value="custom">Escrever uma solicitação…</option>
          </select>
          {requestId === 'custom' ? (
            <textarea
              id="custom-tool-request"
              className="function-custom-request"
              aria-label="Solicitação personalizada"
              placeholder="Escreva sua solicitação"
              rows={3}
              maxLength={1000}
              value={customQuestion}
              disabled={running}
              onChange={(event) => {
                setCustomQuestion(event.target.value);
                clearRun();
              }}
            />
          ) : null}
          <button className="primary-action function-execute" type="button" disabled={running || !question.trim()} onClick={execute}>
            {running ? 'Executando solicitação…' : 'Executar solicitação'}
          </button>
        </div>
        {error ? (
          <p className="error-message function-error" role="alert">{error}</p>
        ) : run?.status === 'max_tool_rounds' && !run.response ? (
          <p className="error-message function-error" role="alert">Execução interrompida pelo limite de chamadas.</p>
        ) : null}
      </section>

      {run ? (
        <>
          <section className="function-section function-execution-section" aria-labelledby="function-flow-title" aria-live="polite">
            <h2 id="function-flow-title">Fluxo de execução</h2>
            {run.tool_events.length > 0 ? (
              <div className="function-call-list">
                {run.tool_events.map((event, index) => <ToolCallFlow event={event} index={index} key={`${event.call_id ?? event.tool_name}-${index}`} />)}
              </div>
            ) : (
              <p className="function-no-call">O modelo não solicitou a execução de uma ferramenta.</p>
            )}
          </section>

          {run.response ? (
            <section className="function-answer-card" aria-labelledby="function-answer-title">
              <h2 id="function-answer-title">Resposta final do modelo</h2>
              <p>{run.response}</p>
            </section>
          ) : null}

          <ToolExecutionDetails run={run} />
        </>
      ) : null}
    </main>
  );
}
