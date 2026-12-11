import { useEffect, useState } from 'react';
import { ModelAnswer } from '../../components/ModelAnswer';
import {
  getContextModelStatus,
  runContext,
  selectContextModel,
  type ContextRunResponse,
  type ContextModelId,
  type ContextStrategy,
  type ContextModelStatus,
} from '../../lib/api';
import { ContextAssemblyDetails } from './ContextAssemblyDetails';

const contextQuestions = [
  { id: 'plan-comparison', question: 'Qual é meu plano atual e quais planos custam menos?' },
  { id: 'billing-date', question: 'Qual é a data de vencimento da minha fatura?' },
];

const strategyLabels: Record<ContextStrategy, string> = {
  broad: 'Contexto amplo',
  selected: 'Contexto selecionado',
};

const strategyColors: Record<ContextStrategy, string> = {
  broad: '#DFA38B',
  selected: '#91B2BF',
};

function runQuestion(run: ContextRunResponse): string | undefined {
  return run.context.available_information.find((item) => item.id === 'current_question')?.content.trim();
}

function metricValue(value: number | null, unit = '', fractionDigits?: number): string {
  if (value === null) return 'Não informado';
  const formatted = fractionDigits === undefined
    ? value.toLocaleString('pt-BR')
    : value.toLocaleString('pt-BR', { minimumFractionDigits: fractionDigits, maximumFractionDigits: fractionDigits });
  return `${formatted}${unit ? ` ${unit}` : ''}`;
}

function variationValue(broad: number | null, selected: number | null): string {
  if (broad === null || selected === null) return 'Indisponível';
  if (broad === 0) return 'Não calculável';
  const percentage = ((selected - broad) / broad) * 100;
  const sign = percentage > 0 ? '+' : percentage < 0 ? '−' : '';
  return `${sign}${Math.abs(percentage).toLocaleString('pt-BR', { maximumFractionDigits: 1, minimumFractionDigits: 1 })}%`;
}

type ComparedMetric = {
  label: string;
  broad: number | null;
  selected: number | null;
  unit?: string;
  fractionDigits?: number;
};

function MetricComparison({ metric }: { metric: ComparedMetric }) {
  const max = Math.max(metric.broad ?? 0, metric.selected ?? 0);
  const values: { strategy: ContextStrategy; value: number | null }[] = [
    { strategy: 'broad', value: metric.broad },
    { strategy: 'selected', value: metric.selected },
  ];

  return (
    <section className="context-metric-comparison" aria-label={metric.label}>
      <h3>{metric.label}</h3>
      <div className="context-metric-bars">
        {values.map(({ strategy, value }) => {
          const width = value === null || max === 0 ? 0 : (value / max) * 100;
          return (
            <div className="context-metric-bar-row" key={strategy}>
              <span className="context-metric-strategy">{strategyLabels[strategy]}</span>
              {value === null ? (
                <span className="context-metric-missing">Não informado</span>
              ) : (
                <div className="context-metric-bar-track" role="img" aria-label={`${strategyLabels[strategy]}: ${metricValue(value, metric.unit)}`}>
                  <span
                    className="context-metric-bar-fill"
                    style={{ width: `${width}%`, backgroundColor: strategyColors[strategy] }}
                  />
                </div>
              )}
              <strong className="context-metric-value">{metricValue(value, metric.unit, metric.fractionDigits)}</strong>
            </div>
          );
        })}
      </div>
    </section>
  );
}

function StrategyComparison({ runs }: { runs: Record<ContextStrategy, ContextRunResponse> }) {
  const metrics: ComparedMetric[] = [
    { label: 'Tokens de entrada', broad: runs.broad.metrics.prompt_tokens, selected: runs.selected.metrics.prompt_tokens },
    { label: 'Tokens gerados', broad: runs.broad.metrics.completion_tokens, selected: runs.selected.metrics.completion_tokens },
    { label: 'Total de tokens', broad: runs.broad.metrics.total_tokens, selected: runs.selected.metrics.total_tokens },
    {
      label: 'Latência',
      broad: runs.broad.metrics.latency_ms === null ? null : runs.broad.metrics.latency_ms / 1000,
      selected: runs.selected.metrics.latency_ms === null ? null : runs.selected.metrics.latency_ms / 1000,
      unit: 's',
      fractionDigits: 2,
    },
  ];

  return (
    <section className="context-comparison" aria-labelledby="context-comparison-title">
      <h2 id="context-comparison-title">Comparação das estratégias</h2>
      <div className="context-comparison-grid">
        {metrics.map((metric) => <MetricComparison key={metric.label} metric={metric} />)}
      </div>
    </section>
  );
}

function StrategyCardHeader({
  strategy,
  context,
}: {
  strategy: ContextStrategy;
  context?: ContextRunResponse['context'];
}) {
  return (
    <span className="context-strategy-card-header-content">
      <span className="context-strategy-swatch" style={{ backgroundColor: strategyColors[strategy] }} />
      <strong className="context-strategy-card-title">{strategyLabels[strategy]}</strong>
      {context ? (
        <svg className="context-strategy-card-chevron" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="m6 9 6 6 6-6" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      ) : <span className="context-strategy-card-chevron-space" aria-hidden="true" />}
      <span className="context-strategy-card-counts" aria-hidden={context ? undefined : true}>
        {context ? (
          <>
            {[
              { value: context.available_information.length, label: 'Disponíveis' },
              { value: context.selected_information.length, label: 'Incluídas' },
              { value: context.discarded_information.length, label: 'Descartadas' },
            ].map((count) => (
              <span className="context-strategy-card-count" key={count.label}>
                <strong>{count.value}</strong>
                <small>{count.label}</small>
              </span>
            ))}
          </>
        ) : null}
      </span>
    </span>
  );
}

function StrategyResultCard({
  strategy,
  run,
  question,
  running,
  runningStrategy,
  failure,
}: {
  strategy: ContextStrategy;
  run?: ContextRunResponse;
  question: string;
  running: boolean;
  runningStrategy: ContextStrategy | null;
  failure?: string;
}) {
  const [expanded, setExpanded] = useState(false);
  const currentRun = run && runQuestion(run) === question.trim() ? run : undefined;
  if (!currentRun) {
    const status = failure
      ? 'Falha nesta execução. Consulte o aviso acima.'
      : runningStrategy === strategy
        ? 'Executando agora…'
        : running
          ? 'Aguardando a etapa sequencial.'
          : null;
    return (
      <article className={`context-strategy-card context-strategy-card-${strategy} context-strategy-pending`}>
        <StrategyCardHeader strategy={strategy} />
        {status ? <p role={runningStrategy === strategy ? 'status' : undefined}>{status}</p> : null}
      </article>
    );
  }

  const { context } = currentRun;
  return (
    <article className={`context-strategy-card context-strategy-card-${strategy}`}>
      <button
        className="context-strategy-card-header"
        type="button"
        aria-expanded={expanded}
        aria-controls={`context-information-${strategy}`}
        onClick={() => setExpanded((open) => !open)}
      >
        <StrategyCardHeader strategy={strategy} context={context} />
      </button>
      <div className="context-strategy-card-content">
        <p className="context-strategy-answer"><ModelAnswer text={currentRun.response} /></p>
        <div id={`context-information-${strategy}`} hidden={!expanded}>
          <ContextAssemblyDetails run={currentRun} />
        </div>
      </div>
    </article>
  );
}

function ComparisonOutcome({ runs }: { runs: Record<ContextStrategy, ContextRunResponse> }) {
  const metrics: ComparedMetric[] = [
    {
      label: 'Informações enviadas',
      broad: runs.broad.context.selected_information.length,
      selected: runs.selected.context.selected_information.length,
    },
    { label: 'Tokens de entrada', broad: runs.broad.metrics.prompt_tokens, selected: runs.selected.metrics.prompt_tokens },
    { label: 'Total de tokens', broad: runs.broad.metrics.total_tokens, selected: runs.selected.metrics.total_tokens },
    {
      label: 'Latência',
      broad: runs.broad.metrics.latency_ms === null ? null : runs.broad.metrics.latency_ms / 1000,
      selected: runs.selected.metrics.latency_ms === null ? null : runs.selected.metrics.latency_ms / 1000,
      unit: 's',
      fractionDigits: 2,
    },
  ];

  return (
    <section className="context-comparison-outcome" aria-labelledby="context-comparison-outcome-title">
      <h2 id="context-comparison-outcome-title">Resultado da comparação · Amplo para selecionado</h2>
      <div className="context-outcome-grid">
        {metrics.map((metric) => (
          <article className="context-outcome-item" key={metric.label}>
            <span className="context-outcome-label">{metric.label}</span>
            <span className="context-outcome-values">
              <span className="context-outcome-old">{metricValue(metric.broad, metric.unit, metric.fractionDigits)}</span>
              <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path d="M5 12h14m-6-6 6 6-6 6" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              <span className="context-outcome-new">{metricValue(metric.selected, metric.unit, metric.fractionDigits)}</span>
            </span>
            <strong className="context-outcome-delta">{variationValue(metric.broad, metric.selected)}</strong>
          </article>
        ))}
      </div>
    </section>
  );
}

export function ContextEngineeringPage() {
  const [questionId, setQuestionId] = useState(contextQuestions[0].id);
  const [model, setModel] = useState<ContextModelId>('qwen');
  const [modelAvailability, setModelAvailability] = useState<Record<ContextModelId, boolean>>({ qwen: false, bonsai: false });
  const [modelsReady, setModelsReady] = useState(false);
  const [modelLoading, setModelLoading] = useState(false);
  const [results, setResults] = useState<Partial<Record<ContextStrategy, ContextRunResponse>>>({});
  const [failures, setFailures] = useState<Partial<Record<ContextStrategy, string>>>({});
  const [running, setRunning] = useState(false);
  const [runningStrategy, setRunningStrategy] = useState<ContextStrategy | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    getContextModelStatus()
      .then((status) => {
        if (!mounted) return;
        syncModelStatus(status);
        if (status.conflict) {
          setError('Há mais de um modelo local ativo. Selecione um modelo para liberar a GPU com segurança.');
        } else if (!status.models[status.selected_model ?? 'qwen'].available) {
          setError(`${status.selected_model === 'bonsai' ? 'Bonsai 2 27B' : 'Qwen3 4B'} está indisponível.`);
        }
      })
      .catch((statusError: unknown) => {
        if (!mounted) return;
        setError(statusError instanceof Error ? statusError.message : 'Não foi possível consultar os modelos locais.');
      })
      .finally(() => {
        if (mounted) setModelsReady(true);
      });
    return () => { mounted = false; };
  }, []);

  const question = contextQuestions.find((item) => item.id === questionId)?.question ?? '';
  const broadRun = results.broad;
  const selectedRun = results.selected;
  const hasBothRuns = broadRun !== undefined && selectedRun !== undefined;
  const sameInference = hasBothRuns
    && runQuestion(broadRun) === question.trim()
    && runQuestion(selectedRun) === question.trim()
    && broadRun.model === selectedRun.model
    && JSON.stringify(broadRun.configuration) === JSON.stringify(selectedRun.configuration);

  function syncModelStatus(status: ContextModelStatus) {
    setModelAvailability({
      qwen: status.models.qwen.available,
      bonsai: status.models.bonsai.available,
    });
    if (status.selected_model) setModel(status.selected_model);
  }

  async function changeModel(nextModel: ContextModelId) {
    if (nextModel === model) return;
    const previousModel = model;
    setModel(nextModel);
    setResults({});
    setFailures({});
    setError(null);
    setModelLoading(true);
    try {
      const status = await selectContextModel(nextModel);
      syncModelStatus(status);
      setModel(nextModel);
      if (!status.models[nextModel].available) setError(`${nextModel === 'qwen' ? 'Qwen3 4B' : 'Bonsai 2 27B'} está indisponível.`);
    } catch (selectionError: unknown) {
      setModel(previousModel);
      setError(selectionError instanceof Error ? selectionError.message : 'Não foi possível ativar o modelo local.');
    } finally {
      setModelLoading(false);
    }
  }

  async function executeComparison() {
    if (!question.trim() || !modelAvailability[model] || !modelsReady || modelLoading) return;
    setRunning(true);
    setRunningStrategy(null);
    setFailures({});
    setError(null);
    setResults({});

    const failedRuns: string[] = [];
    try {
      for (const strategy of ['broad', 'selected'] as const) {
        setRunningStrategy(strategy);
        try {
          const result = await runContext({ strategy, question, model });
          setResults((current) => ({ ...current, [strategy]: result }));
        } catch (runError: unknown) {
          const message = runError instanceof Error ? runError.message : 'a inferência não foi concluída.';
          setFailures((current) => ({ ...current, [strategy]: message }));
          failedRuns.push(`Falha ao executar ${strategyLabels[strategy].toLowerCase()}: ${message}`);
        }
      }
      if (failedRuns.length > 0) {
        setError(failedRuns.join(' '));
      }
    } finally {
      setRunning(false);
      setRunningStrategy(null);
    }
  }

  function changeQuestion(nextId: string) {
    setQuestionId(nextId);
    setResults({});
    setFailures({});
    setError(null);
  }

  const showResults = running
    || broadRun !== undefined
    || selectedRun !== undefined
    || Object.keys(failures).length > 0;

  return (
    <main className="study-main context-engineering-page">
      <div className="study-intro">
        <h1>Context Engineering</h1>
        <p className="context-keywords">Seleção · Organização · Gerenciamento de contexto</p>
        <p className="context-components">System Prompt · Histórico · Dados do cliente · Documentos · User Prompt</p>
      </div>

      <section className="study-section" aria-labelledby="context-assembly-title">
        <h2 id="context-assembly-title">Context Assembly</h2>
        <div className="context-controls">
          <select
            id="context-model-choice"
            className="text-field select-field"
            aria-label="Modelo local"
            value={model}
            disabled={!modelsReady || running || modelLoading}
            onChange={(event) => { void changeModel(event.target.value as ContextModelId); }}
          >
            <option value="qwen">Qwen3 4B</option>
            <option value="bonsai">Bonsai 2 27B</option>
          </select>

          <select
            id="context-question-choice"
            className="text-field select-field"
            aria-label="Pergunta para comparar"
            value={questionId}
            disabled={!modelsReady || running || modelLoading}
            onChange={(event) => changeQuestion(event.target.value)}
          >
            {contextQuestions.map((item) => <option key={item.id} value={item.id}>{item.question}</option>)}
          </select>

          <button className="primary-action" type="button" disabled={!modelsReady || modelLoading || running || !modelAvailability[model] || !question.trim()} onClick={executeComparison}>
            {!modelsReady || modelLoading ? 'Carregando modelo…' : running ? 'Executando comparação…' : 'Executar comparação'}
          </button>
        </div>
        {error ? <p className="error-message" role="alert">{error}</p> : null}
      </section>

      <section className="result-section" aria-live="polite">
        <section className="context-strategy-results" aria-label="Painéis de contexto">
          {showResults ? <h2 id="context-strategy-results-title">Contextos montados</h2> : null}
          <div className="context-strategy-grid">
            <StrategyResultCard
              strategy="broad"
              run={broadRun}
              question={question}
              running={running}
              runningStrategy={runningStrategy}
              failure={failures.broad}
            />
            <StrategyResultCard
              strategy="selected"
              run={selectedRun}
              question={question}
              running={running}
              runningStrategy={runningStrategy}
              failure={failures.selected}
            />
          </div>
        </section>
        {sameInference && broadRun && selectedRun ? (
          <>
            <StrategyComparison runs={{ broad: broadRun, selected: selectedRun }} />
            <ComparisonOutcome runs={{ broad: broadRun, selected: selectedRun }} />
          </>
        ) : null}
      </section>
    </main>
  );
}
