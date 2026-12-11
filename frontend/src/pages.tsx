import { lazy, Suspense } from 'react';
import { Link, Route, Routes } from 'react-router-dom';
import { ConceptIcon } from './components/ConceptIcon';
import { Shell } from './components/Shell';
import { concepts } from './data/concepts';

const PromptEngineeringPage = lazy(() =>
  import('./features/prompt-engineering/PromptEngineeringPage').then((module) => ({
    default: module.PromptEngineeringPage,
  })),
);
const ContextEngineeringPage = lazy(() =>
  import('./features/context-engineering/ContextEngineeringPage').then((module) => ({
    default: module.ContextEngineeringPage,
  })),
);
const FunctionToolCallingPage = lazy(() =>
  import('./features/function-tool-calling/FunctionToolCallingPage').then((module) => ({
    default: module.FunctionToolCallingPage,
  })),
);
const StructuredOutputsPage = lazy(() =>
  import('./features/structured-outputs/StructuredOutputsPage').then((module) => ({
    default: module.StructuredOutputsPage,
  })),
);
const GuardrailsPage = lazy(() =>
  import('./features/guardrails/GuardrailsPage').then((module) => ({
    default: module.GuardrailsPage,
  })),
);
const DeterministicEnforcementPage = lazy(() =>
  import('./features/deterministic-enforcement/DeterministicEnforcementPage').then((module) => ({
    default: module.DeterministicEnforcementPage,
  })),
);

function BloomArt() {
  return (
    <svg
      viewBox="0 0 200 220"
      className="hero-art"
      aria-hidden="true"
      focusable="false"
    >
      <path
        d="M32 92C10 58 29 28 65 31C90 4 130 20 142 48C177 39 195 70 179 99C201 128 178 160 147 159C136 192 96 203 72 178C36 184 14 150 29 122C17 112 18 101 32 92Z"
        fill="#e4a58e"
      />
      <path
        d="M54 77C50 51 80 39 103 55C129 40 154 63 150 89C174 105 163 138 138 142C129 167 92 170 78 145C54 146 34 122 45 100Z"
        fill="#9fbac9"
      />
      <circle cx="100" cy="106" r="40" fill="#f7dfb0" />
      <circle cx="100" cy="106" r="22" fill="#fff3df" />
      <g stroke="#795f54" fill="none" strokeWidth="1">
        <ellipse cx="100" cy="106" rx="12" ry="33" transform="rotate(28 100 106)" />
        <ellipse cx="100" cy="106" rx="12" ry="33" transform="rotate(118 100 106)" />
        <circle cx="100" cy="106" r="4" />
      </g>
    </svg>
  );
}

function HomePage() {
  return (
    <main className="home-main">
      <section className="hero" aria-labelledby="home-title">
        <div>
          <h1 id="home-title">Prompt &amp; Context Engineering</h1>
          <p>
            Instruções, contexto, integração de ferramentas e segurança em aplicações com LLMs.
          </p>
        </div>
        <BloomArt />
      </section>

      <section className="concept-index" aria-label="Conceitos de AI Engineering">
        {concepts.map((concept) => (
          <Link className="concept-entry" key={concept.slug} to={`/${concept.slug}`}>
            <span className="concept-icon" style={{ backgroundColor: concept.color }}>
              <ConceptIcon index={concept.icon} />
            </span>
            <span className="concept-copy">
              <strong>{concept.title}</strong>
              <span>{concept.description}</span>
            </span>
          </Link>
        ))}
      </section>
    </main>
  );
}

function NotFoundPage() {
  return (
    <main className="future-main">
      <h1>Página não encontrada</h1>
      <p><Link to="/">Voltar ao início</Link></p>
    </main>
  );
}

export function Pages() {
  return (
    <Shell>
      <Suspense fallback={<main className="study-main"><p role="status">Carregando página…</p></main>}>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/prompt-engineering" element={<PromptEngineeringPage />} />
          <Route path="/context-engineering" element={<ContextEngineeringPage />} />
          <Route path="/function-tool-calling" element={<FunctionToolCallingPage />} />
          <Route path="/structured-outputs" element={<StructuredOutputsPage />} />
          <Route path="/guardrails" element={<GuardrailsPage />} />
          <Route path="/deterministic-enforcement" element={<DeterministicEnforcementPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </Suspense>
    </Shell>
  );
}
