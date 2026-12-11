import type { InferenceConfiguration, InferenceMetrics } from '../lib/api';
import { DisclosureSummary } from './DisclosureSummary';

type ExecutionMetadataProps = {
  model: string;
  metrics: InferenceMetrics;
  configuration: InferenceConfiguration;
};

function formatNumber(value: number): string {
  return value.toLocaleString('pt-BR');
}

export function ExecutionMetadata({ model, metrics, configuration }: ExecutionMetadataProps) {
  return (
    <>
      <div className="execution-metadata" aria-label="Métricas reais da execução">
        <div>
          <span>Modelo</span>
          <strong>{model}</strong>
        </div>
        <div>
          <span>Latência do backend</span>
          <strong>{formatNumber(metrics.latency_ms)} ms</strong>
        </div>
        <div>
          <span>Duração reportada pelo Ollama</span>
          <strong>
            {metrics.ollama_duration_ms === null
              ? 'Não informada'
              : `${formatNumber(metrics.ollama_duration_ms)} ms`}
          </strong>
        </div>
        <div>
          <span>Tokens de entrada</span>
          <strong>{metrics.prompt_tokens === null ? 'Não informado' : formatNumber(metrics.prompt_tokens)}</strong>
        </div>
        <div>
          <span>Tokens de resposta</span>
          <strong>
            {metrics.completion_tokens === null ? 'Não informado' : formatNumber(metrics.completion_tokens)}
          </strong>
        </div>
        <div>
          <span>Total de tokens</span>
          <strong>{metrics.total_tokens === null ? 'Não informado' : formatNumber(metrics.total_tokens)}</strong>
        </div>
      </div>
      <details className="technical-details">
        <DisclosureSummary>Configuração usada na requisição</DisclosureSummary>
        <div className="source-panel">
          <p>Temperatura: {configuration.temperature}</p>
          <p>Seed: {configuration.seed}</p>
          <p>Thinking solicitado: desativado</p>
        </div>
      </details>
    </>
  );
}
