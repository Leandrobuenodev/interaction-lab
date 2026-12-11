import { useEffect, useMemo, useState } from 'react';
import { DisclosureSummary } from '../../components/DisclosureSummary';
import { ExecutionMetadata } from '../../components/ExecutionMetadata';
import { ModelAnswer } from '../../components/ModelAnswer';
import { getPromptVersions, runPrompt, type PromptRunResponse, type PromptVersion, type PromptVersionId } from '../../lib/api';

const promptQuestions = [
  { id: 'objective', label: 'Pergunta objetiva', question: 'Quanto custa o plano Essencial?' },
  { id: 'nonexistent', label: 'Informação inexistente', question: 'Quanto custa o plano Telária Premium de 500 GB?' },
  { id: 'ambiguous', label: 'Ambiguidade', question: 'Quero trocar para aquele plano melhor. Quanto custa?' },
];
const customQuestionId = 'custom';

export function PromptEngineeringPage() {
  const [versions, setVersions] = useState<PromptVersion[]>([]);
  const [versionId, setVersionId] = useState<PromptVersionId>('v1');
  const [draft, setDraft] = useState('');
  const [questionId, setQuestionId] = useState(promptQuestions[0].id);
  const [customQuestion, setCustomQuestion] = useState('');
  const [result, setResult] = useState<PromptRunResponse | null>(null);
  const [loadingVersions, setLoadingVersions] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getPromptVersions()
      .then((loadedVersions) => {
        if (!active) return;
        setVersions(loadedVersions);
        setDraft(loadedVersions[0]?.content ?? '');
      })
      .catch((loadError: unknown) => {
        if (active) setError(loadError instanceof Error ? loadError.message : 'Não foi possível carregar os prompts.');
      })
      .finally(() => {
        if (active) setLoadingVersions(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const activeVersion = versions.find((version) => version.version === versionId);
  const question = useMemo(() => {
    if (questionId === customQuestionId) return customQuestion;
    return promptQuestions.find((item) => item.id === questionId)?.question ?? '';
  }, [customQuestion, questionId]);
  const isTemporary = Boolean(activeVersion && draft !== activeVersion.content);

  function chooseVersion(version: PromptVersion) {
    setVersionId(version.version);
    setDraft(version.content);
    setResult(null);
    setError(null);
  }

  async function executePrompt() {
    if (!activeVersion || !question.trim()) return;
    setRunning(true);
    setResult(null);
    setError(null);
    try {
      const response = await runPrompt({
        version: versionId,
        question,
        ...(isTemporary ? { prompt_override: draft } : {}),
      });
      setResult(response);
    } catch (runError: unknown) {
      setError(runError instanceof Error ? runError.message : 'A inferência não foi concluída.');
    } finally {
      setRunning(false);
    }
  }

  return (
    <main className="study-main">
      <div className="study-intro">
        <h1>Prompt Engineering</h1>
        <p>
          Construção, teste e otimização das instruções fornecidas ao LLM, considerando o comportamento esperado,
          os objetivos da aplicação e suas regras de negócio.
        </p>
      </div>

      <section className="study-section" aria-labelledby="prompt-version-title">
        <h2 id="prompt-version-title">System Prompt</h2>
        <p>Selecione uma versão ou edite uma cópia temporária. Os arquivos originais permanecem no backend.</p>
        <div className="tabs" role="tablist" aria-label="Versão do System Prompt">
          {versions.map((version) => (
            <button
              type="button"
              role="tab"
              aria-selected={version.version === versionId}
              className={version.version === versionId ? 'active' : ''}
              key={version.version}
              disabled={running}
              onClick={() => chooseVersion(version)}
            >
              {version.label}
            </button>
          ))}
        </div>
        {loadingVersions ? <p role="status">Carregando versões do backend…</p> : null}
        <label className="field-label" htmlFor="system-prompt-editor">
          Instruções completas
          {isTemporary ? <span className="temporary-label">Edição temporária</span> : null}
        </label>
        <textarea
          id="system-prompt-editor"
          className="text-field prompt-editor"
          rows={12}
          value={draft}
          onChange={(event) => {
            setDraft(event.target.value);
            setResult(null);
            setError(null);
          }}
          disabled={loadingVersions || running || !activeVersion}
        />
      </section>

      <section className="study-section question-section" aria-labelledby="prompt-question-title">
        <h2 id="prompt-question-title">Pergunta</h2>
        <label className="field-label" htmlFor="prompt-question-choice">Escolha uma pergunta ou escreva a sua</label>
        <select
          id="prompt-question-choice"
          className="text-field select-field"
          value={questionId}
          disabled={running}
          onChange={(event) => {
            setQuestionId(event.target.value);
            setResult(null);
            setError(null);
          }}
        >
          {promptQuestions.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
          <option value={customQuestionId}>Escrever uma pergunta…</option>
        </select>
        {questionId === customQuestionId ? (
          <label className="field-label question-custom-label" htmlFor="prompt-custom-question">
            Pergunta personalizada
            <textarea
              id="prompt-custom-question"
              className="text-field"
              rows={3}
              maxLength={1000}
              value={customQuestion}
              disabled={running}
              onChange={(event) => {
                setCustomQuestion(event.target.value);
                setResult(null);
                setError(null);
              }}
            />
          </label>
        ) : (
          <div className="sheet question-sheet"><p>{question}</p></div>
        )}
        <button
          className="primary-action"
          type="button"
          disabled={loadingVersions || running || !activeVersion || !question.trim()}
          onClick={executePrompt}
        >
          {running ? 'Executando inferência…' : 'Executar prompt'}
        </button>
        {error ? <p className="error-message" role="alert">{error}</p> : null}
      </section>

      {result ? (
        <section className="result-section" aria-live="polite">
          <div className="result-panel">
            <div className="result-heading">
              <h2>Resposta do modelo</h2>
              <span className="run-version">{result.label}{result.temporary_prompt ? ' · edição temporária' : ''}</span>
            </div>
            <p className="answer-text"><ModelAnswer text={result.response} /></p>
          </div>
          <ExecutionMetadata model={result.model} metrics={result.metrics} configuration={result.configuration} />
          <details className="technical-details">
            <DisclosureSummary>System Prompt efetivamente enviado</DisclosureSummary>
            <div className="source-panel"><pre>{result.effective_prompt}</pre></div>
          </details>
          <details className="technical-details">
            <DisclosureSummary>Contexto de negócio e pergunta enviados</DisclosureSummary>
            <div className="source-panel"><pre>{result.effective_context}</pre></div>
          </details>
        </section>
      ) : null}

      {!result && !running && !error ? (
        <p className="empty-state">A resposta e as métricas aparecerão após uma inferência real.</p>
      ) : null}
    </main>
  );
}
