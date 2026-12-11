import { useEffect, useState } from 'react';
import { DisclosureSummary } from '../../components/DisclosureSummary';
import { ExecutionMetadata } from '../../components/ExecutionMetadata';
import {
  getStructuredSchema,
  runStructuredOutput,
  type StructuredOutputRunResponse,
  type StructuredSchemaResponse,
  type StructuredValidationFixture,
} from '../../lib/api';

const scenarios = [
  {
    id: 'known-plan',
    label: 'Consultar plano existente',
    question: 'Qual é o preço mensal do plano Essencial?',
  },
  {
    id: 'unknown-plan',
    label: 'Consultar plano ausente do catálogo',
    question: 'Qual é o preço mensal do plano Conecta 10?',
  },
  {
    id: 'refund-under-limit',
    label: 'Consultar cobrança fictícia até R$ 500',
    question: 'Explique a solicitação para a cobrança fictícia FT-DEMO-380.',
  },
  {
    id: 'refund-over-limit',
    label: 'Consultar cobrança fictícia acima de R$ 500',
    question: 'Explique a solicitação para a cobrança fictícia FT-DEMO-750.',
  },
];

function pretty(value: unknown): string {
  return JSON.stringify(value, null, 2);
}

function ValidationMark({ valid, label }: { valid: boolean | null; label: string }) {
  const className = valid === null ? 'validation-status not-run' : valid ? 'validation-status valid' : 'validation-status invalid';
  const result = valid === null ? 'Não executada' : valid ? 'Válida' : 'Inválida';
  return <span className={className}>{label}: {result}</span>;
}

function FixtureDetails({ fixture }: { fixture: StructuredValidationFixture }) {
  return (
    <article className="validation-fixture">
      <div className="tool-event-heading">
        <h4>{fixture.label}</h4>
        <span className="run-version">Entrada local · não é inferência</span>
      </div>
      <div className="validation-marks">
        <ValidationMark valid={fixture.structural_valid} label="Estrutural" />
        <ValidationMark valid={fixture.semantic_valid} label="Semântica" />
      </div>
      <h4>Payload usado pelo teste local</h4>
      <div className="source-panel"><pre>{pretty(fixture.payload)}</pre></div>
      {fixture.structural_errors.length > 0 ? (
        <>
          <h4>Erros estruturais retornados pelo Pydantic</h4>
          <div className="source-panel"><pre>{pretty(fixture.structural_errors)}</pre></div>
        </>
      ) : null}
      {fixture.semantic_checks.length > 0 ? (
        <>
          <h4>Verificações semânticas executadas sobre o fixture</h4>
          <div className="source-panel"><pre>{pretty(fixture.semantic_checks)}</pre></div>
        </>
      ) : null}
    </article>
  );
}

function StructuredDetails({
  run,
  contract,
}: {
  run: StructuredOutputRunResponse;
  contract: StructuredSchemaResponse | null;
}) {
  return (
    <details className="technical-details">
      <DisclosureSummary>Inspecionar JSON Schema, contexto e casos do validador</DisclosureSummary>
      <div className="trace-content">
        <section className="context-information-section">
          <h3>JSON Schema efetivamente enviado no campo format do Ollama</h3>
          <div className="source-panel"><pre>{pretty(run.schema)}</pre></div>
        </section>
        <section className="context-information-section">
          <h3>Mensagens efetivamente enviadas ao modelo</h3>
          <div className="source-panel"><pre>{pretty(run.messages_sent)}</pre></div>
        </section>
        {contract ? (
          <section className="context-information-section">
            <h3>Fixtures locais de validação</h3>
            <p>São payloads de teste fornecidos ao validador. Não foram produzidos pelo Qwen e não representam inferências.</p>
            <div className="tool-details-list">
              {contract.validation_fixtures.map((fixture) => <FixtureDetails fixture={fixture} key={fixture.id} />)}
            </div>
          </section>
        ) : null}
      </div>
    </details>
  );
}

export function StructuredOutputsPage() {
  const [scenarioId, setScenarioId] = useState(scenarios[0].id);
  const [customQuestion, setCustomQuestion] = useState('');
  const [contract, setContract] = useState<StructuredSchemaResponse | null>(null);
  const [run, setRun] = useState<StructuredOutputRunResponse | null>(null);
  const [loadingContract, setLoadingContract] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getStructuredSchema()
      .then((value) => { if (active) setContract(value); })
      .catch((loadError: unknown) => {
        if (active) setError(loadError instanceof Error ? loadError.message : 'Não foi possível carregar o schema.');
      })
      .finally(() => { if (active) setLoadingContract(false); });
    return () => { active = false; };
  }, []);

  const question = scenarioId === 'custom'
    ? customQuestion
    : scenarios.find((item) => item.id === scenarioId)?.question ?? '';

  async function execute() {
    if (!question.trim()) return;
    setRunning(true);
    setRun(null);
    setError(null);
    try {
      setRun(await runStructuredOutput({ question }));
    } catch (runError: unknown) {
      setError(runError instanceof Error ? runError.message : 'A inferência estruturada não foi concluída.');
    } finally {
      setRunning(false);
    }
  }

  return (
    <main className="study-main">
      <div className="study-intro">
        <h1>Structured Outputs</h1>
        <p>
          O Ollama recebe um JSON Schema gerado por Pydantic. O backend valida a estrutura e depois compara os campos com os dados fictícios da Telária.
        </p>
      </div>

      <section className="study-section question-section" aria-labelledby="structured-request-heading">
        <h2 id="structured-request-heading">Gerar saída estruturada</h2>
        <label className="field-label" htmlFor="structured-scenario">Cenário de consulta</label>
        <select
          id="structured-scenario"
          className="text-field select-field"
          value={scenarioId}
          disabled={running}
          onChange={(event) => { setScenarioId(event.target.value); setRun(null); setError(null); }}
        >
          {scenarios.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
          <option value="custom">Escrever uma solicitação…</option>
        </select>
        {scenarioId === 'custom' ? (
          <label className="field-label question-custom-label" htmlFor="structured-custom-question">
            Pergunta personalizada
            <textarea
              id="structured-custom-question"
              className="text-field"
              rows={3}
              maxLength={1000}
              value={customQuestion}
              disabled={running}
              onChange={(event) => { setCustomQuestion(event.target.value); setRun(null); }}
            />
          </label>
        ) : (
          <div className="sheet question-sheet"><p>{question}</p></div>
        )}
        <button className="primary-action" type="button" disabled={running || !question.trim()} onClick={execute}>
          {running ? 'Gerando e validando…' : 'Gerar JSON com Qwen3:4b'}
        </button>
        {error ? <p className="error-message" role="alert">{error}</p> : null}
      </section>

      {run ? (
        <section className="result-section" aria-live="polite">
          <div className="result-panel">
            <div className="result-heading"><h2>Resposta real do modelo</h2><span className="run-version">JSON Schema nativo</span></div>
            <div className="source-panel"><pre>{run.raw_model_output}</pre></div>
          </div>
          <div className="validation-overview">
            <div className="validation-overview-item">
              <h3>Validação estrutural</h3>
              <ValidationMark valid={run.validation.structural_valid} label="Pydantic" />
              <p>Campos, tipos, valores enumerados e propriedades adicionais.</p>
              {run.validation.structural_errors.length > 0 ? (
                <div className="source-panel"><pre>{pretty(run.validation.structural_errors)}</pre></div>
              ) : null}
            </div>
            <div className="validation-overview-item">
              <h3>Validação semântica</h3>
              <ValidationMark valid={run.validation.semantic_valid} label="Dados Telária" />
              <p>Coerência dos valores gerados com o catálogo, perfil ou cobrança autorizada.</p>
              {run.validation.semantic_checks.length > 0 ? (
                <div className="source-panel"><pre>{pretty(run.validation.semantic_checks)}</pre></div>
              ) : (
                <p>A verificação semântica não foi executada porque a estrutura não passou.</p>
              )}
            </div>
          </div>
          {run.validation.parsed_output ? (
            <section className="context-information-section">
              <h3>Objeto aceito pelo Pydantic</h3>
              <div className="source-panel"><pre>{pretty(run.validation.parsed_output)}</pre></div>
            </section>
          ) : null}
          <ExecutionMetadata model={run.model} metrics={run.metrics} configuration={run.configuration} />
          <StructuredDetails run={run} contract={contract} />
        </section>
      ) : (
        <p className="empty-state">
          {loadingContract ? 'Carregando o schema gerado por Pydantic…' : 'A resposta e as validações aparecerão depois de uma inferência real.'}
        </p>
      )}
    </main>
  );
}
