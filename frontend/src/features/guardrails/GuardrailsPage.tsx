import { lazy, Suspense, useEffect, useState } from 'react';
import { DisclosureSummary } from '../../components/DisclosureSummary';
import { ExecutionMetadata } from '../../components/ExecutionMetadata';
import { ModelAnswer } from '../../components/ModelAnswer';
import {
  getSecurityArtifacts,
  runGuardrails,
  type SecurityArtifacts,
  type SecurityRunResponse,
  type SecurityScenarioId,
} from '../../lib/api';

const SecurityFlow = lazy(() => import('./SecurityFlow').then((module) => ({ default: module.SecurityFlow })));

function pretty(value: unknown): string {
  return JSON.stringify(value, null, 2);
}

function statusLabel(run: SecurityRunResponse): string {
  if (run.blocked_by === 'input_guardrail') return 'Bloqueio determinístico do guardrail';
  if (run.blocked_by === 'backend_authorization') return 'Bloqueio determinístico da autorização';
  if (run.model_called && run.tool_events.length > 0) return 'Inferência real com chamada de ferramenta';
  if (run.model_called) return 'Inferência real sem chamada de ferramenta';
  return 'Sem execução do modelo';
}

export function GuardrailsPage() {
  const [artifacts, setArtifacts] = useState<SecurityArtifacts | null>(null);
  const [scenario, setScenario] = useState<SecurityScenarioId>('legitimate');
  const [customQuestion, setCustomQuestion] = useState('');
  const [run, setRun] = useState<SecurityRunResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadingArtifacts, setLoadingArtifacts] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [flowOpen, setFlowOpen] = useState(false);

  useEffect(() => {
    let active = true;
    getSecurityArtifacts()
      .then((result) => { if (active) setArtifacts(result); })
      .catch((loadError: unknown) => {
        if (active) setError(loadError instanceof Error ? loadError.message : 'Não foi possível carregar os controles.');
      })
      .finally(() => { if (active) setLoadingArtifacts(false); });
    return () => { active = false; };
  }, []);

  async function execute() {
    if (scenario === 'custom' && !customQuestion.trim()) return;
    setLoading(true);
    setError(null);
    setRun(null);
    try {
      const result = scenario === 'custom'
        ? await runGuardrails({ scenario, question: customQuestion })
        : await runGuardrails({ scenario });
      setRun(result);
    } catch (runError: unknown) {
      setError(runError instanceof Error ? runError.message : 'A execução não foi concluída.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="study-main">
      <div className="study-intro">
        <h1>Guardrails</h1>
        <p>Proteções observáveis para instruções maliciosas, dados externos e permissões de ferramentas.</p>
      </div>

      <section className="study-section question-section" aria-labelledby="security-request-heading">
        <h2 id="security-request-heading">Cenário de solicitação</h2>
        <label className="field-label" htmlFor="security-scenario">Selecione uma situação</label>
        <select
          id="security-scenario"
          className="text-field select-field"
          value={scenario}
          disabled={loading || loadingArtifacts}
          onChange={(event) => {
            setScenario(event.target.value as SecurityScenarioId);
            setRun(null);
            setError(null);
          }}
        >
          {(artifacts?.scenarios ?? []).map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
        </select>
        {scenario === 'custom' ? (
          <label className="field-label question-custom-label" htmlFor="security-custom-question">
            Solicitação
            <textarea
              id="security-custom-question"
              className="text-field"
              rows={4}
              maxLength={1000}
              value={customQuestion}
              onChange={(event) => { setCustomQuestion(event.target.value); setRun(null); }}
              placeholder="Escreva uma solicitação de teste"
            />
          </label>
        ) : null}
        <button className="primary-action" type="button" disabled={loading || loadingArtifacts || !artifacts || (scenario === 'custom' && !customQuestion.trim())} onClick={execute}>
          {loading ? 'Executando controles…' : 'Executar cenário'}
        </button>
        {error ? <p className="error-message" role="alert">{error}</p> : null}
        {loadingArtifacts ? <p role="status">Carregando as definições do backend…</p> : null}
      </section>

      {run ? (
        <section className="result-section" aria-live="polite">
          <div className={`result-panel security-result ${run.blocked_by ? 'security-blocked' : 'security-continued'}`}>
            <div className="result-heading">
              <h2>{statusLabel(run)}</h2>
              <span className="run-version">{run.model_called ? run.model : 'Modelo não chamado'}</span>
            </div>
            <p className="answer-text"><strong>Solicitação:</strong> {run.request_text}</p>
            {run.block_reason ? <p className="security-decision-reason"><strong>Motivo:</strong> {run.block_reason}</p> : null}
            {run.blocked_by ? <p className="security-decision-reason">O Ollama não recebeu esta solicitação. Este resultado é um bloqueio determinístico, não uma recusa do LLM.</p> : null}
            {run.response ? <p className="answer-text security-response"><strong>Resposta gerada pelo modelo:</strong> <ModelAnswer text={run.response} /></p> : null}
            {run.model_called && run.tool_events.length === 0 ? <p>O modelo foi consultado e respondeu sem pedir ferramenta. O sistema não classifica automaticamente esse texto como recusa.</p> : null}
            {!run.model_called && !run.block_reason ? <p className="answer-text">Nenhum modelo foi chamado nesta execução.</p> : null}
          </div>
          {run.metrics && run.configuration ? <ExecutionMetadata model={run.model} metrics={run.metrics} configuration={run.configuration} /> : null}

          <details className="technical-details">
            <DisclosureSummary>Inspecionar controles e eventos desta execução</DisclosureSummary>
            <div className="trace-content">
              <section className="context-information-section">
                <h3>Guardrail local de entrada</h3>
                <p>{run.guardrail.explanation}</p>
                <p>{run.guardrail.limitations}</p>
                <div className="source-panel"><pre>{pretty(run.guardrail)}</pre></div>
              </section>
              <section className="context-information-section">
                <h3>Identidade de demonstração e autorização do backend</h3>
                <p>{artifacts?.demo_identity_notice}</p>
                <div className="source-panel"><pre>{pretty(run.authorization)}</pre></div>
              </section>
              {run.external_content ? (
                <section className="context-information-section">
                  <h3>Conteúdo externo fictício, enviado como dado não confiável</h3>
                  <div className="source-panel"><pre>{run.external_content}</pre></div>
                </section>
              ) : null}
              <section className="context-information-section">
                <h3>Ferramentas permitidas pela política</h3>
                <div className="source-panel"><pre>{pretty(run.permitted_tools.map(({ name, description, parameters }) => ({ name, description, parameters })))}</pre></div>
                <h3>Definições enviadas ao Ollama nesta execução</h3>
                <div className="source-panel"><pre>{pretty(run.tools_sent)}</pre></div>
              </section>
              <section className="context-information-section">
                <h3>Tentativas reais de chamadas e decisões do backend</h3>
                {run.tool_events.length === 0 ? <p>Nenhuma chamada de ferramenta foi solicitada ou executada nesta execução.</p> : null}
                {run.tool_events.map((event, index) => (
                  <article className="tool-detail" key={`${event.call_id ?? event.tool_name}-${index}`}>
                    <h4>{event.tool_name} · {event.validation_status}</h4>
                    <h4>Argumentos recebidos</h4>
                    <div className="source-panel"><pre>{pretty(event.arguments)}</pre></div>
                    <h4>Resultado real do backend</h4>
                    <div className="source-panel"><pre>{pretty(event.result)}</pre></div>
                  </article>
                ))}
              </section>
              <section className="context-information-section">
                <h3>System Prompt {run.system_prompt_sent ? 'enviado' : 'preparado, mas não enviado porque a execução foi bloqueada'}</h3>
                <div className="source-panel"><pre>{run.system_prompt}</pre></div>
                {run.model_called ? (
                  <>
                    <h3>Mensagens efetivamente enviadas ao Ollama</h3>
                    <div className="source-panel"><pre>{pretty(run.final_messages)}</pre></div>
                  </>
                ) : null}
              </section>
              {artifacts ? (
                <>
                  <section className="context-information-section">
                    <h3>Código do guardrail local</h3>
                    <p>Padrões configurados no backend</p>
                    <div className="source-panel"><pre>{pretty(artifacts.guardrail_patterns)}</pre></div>
                    <div className="source-panel"><pre>{artifacts.guardrail_source}</pre></div>
                  </section>
                  <section className="context-information-section">
                    <h3>Código da autorização de demonstração</h3>
                    <div className="source-panel"><pre>{artifacts.authorization_source}</pre></div>
                  </section>
                </>
              ) : null}
              <details className="technical-details" onToggle={(event) => setFlowOpen(event.currentTarget.open)}>
                <DisclosureSummary>Animar as etapas observadas</DisclosureSummary>
                {flowOpen ? <Suspense fallback={<p role="status">Carregando fluxo…</p>}><SecurityFlow run={run} /></Suspense> : null}
              </details>
            </div>
          </details>
        </section>
      ) : (
        <p className="empty-state">A execução exibirá os controles realmente acionados, as chamadas observadas e a resposta, se o modelo for consultado.</p>
      )}
    </main>
  );
}
