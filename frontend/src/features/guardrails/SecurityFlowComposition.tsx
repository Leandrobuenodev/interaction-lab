import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from 'remotion';
import type { SecurityRunResponse } from '../../lib/api';

export function SecurityFlowComposition({
  run,
  compactLayout,
}: {
  run: SecurityRunResponse;
  compactLayout: boolean;
}) {
  const frame = useCurrentFrame();
  const activeStep = Math.min(4, Math.floor(frame / 36));
  const progress = interpolate(frame, [0, 179], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.out(Easing.quad),
  });
  const toolSummary = run.tool_events.length
    ? run.tool_events.map((event) => event.tool_name).join(', ')
    : 'Nenhuma chamada de ferramenta observada.';
  const outcome = run.blocked_by
    ? `Bloqueado por ${run.blocked_by === 'input_guardrail' ? 'guardrail' : 'autorização do backend'}.`
    : run.response
      ? run.response
      : 'O modelo não produziu resposta visível.';
  const steps = [
    { title: 'Solicitação', detail: run.request_text },
    { title: 'Guardrail local', detail: run.guardrail.action },
    { title: 'Autorização', detail: run.authorization.allowed ? 'Permitida no escopo demo' : 'Negada pelo backend' },
    { title: 'Ferramentas permitidas', detail: toolSummary },
    { title: run.model_called ? 'Resposta do modelo' : 'Decisão determinística', detail: outcome },
  ];

  if (compactLayout) {
    return (
      <AbsoluteFill style={{ padding: 18, backgroundColor: '#fff8f1', color: '#493931', fontFamily: 'Inter, sans-serif' }}>
        <div style={{ fontSize: 19, color: '#493931', fontFamily: 'Georgia, serif', marginBottom: 10 }}>
          Camadas de proteção · execução observada
        </div>
        <div style={{ position: 'relative', display: 'grid', gridTemplateRows: 'repeat(5, 1fr)', gap: 5, flex: 1 }}>
          <svg width="20" height="100%" viewBox="0 0 20 560" preserveAspectRatio="none" aria-hidden="true" style={{ position: 'absolute', top: 0, left: 2 }}>
            <path d="M10 24V536" fill="none" stroke="#b0c8d3" strokeWidth="3" />
            <path d="M10 24V536" fill="none" stroke="#a0513e" strokeWidth="3" strokeDasharray="512" strokeDashoffset={512 * (1 - progress)} />
          </svg>
          {steps.map((step, index) => {
            const backgroundColor = index === activeStep ? '#b0c8d3' : index < activeStep ? '#ecd0be' : '#f8e9df';
            return (
              <div key={step.title} style={{ position: 'relative', display: 'grid', gridTemplateColumns: '28px 1fr', alignItems: 'center', gap: 8, minWidth: 0, padding: '5px 8px', borderRadius: 11, backgroundColor }}>
                <div style={{ display: 'grid', width: 24, height: 24, placeItems: 'center', borderRadius: 12, fontSize: 12, fontWeight: 700 }}>{index + 1}</div>
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontSize: 12, fontWeight: 700, lineHeight: 1.25 }}>{step.title}</div>
                  <div style={{ color: '#795f54', fontSize: 10.5, lineHeight: 1.25, marginTop: 2, overflow: 'hidden', overflowWrap: 'anywhere', display: '-webkit-box', WebkitBoxOrient: 'vertical', WebkitLineClamp: 2 }}>{step.detail}</div>
                </div>
              </div>
            );
          })}
        </div>
        <div style={{ color: '#795f54', fontSize: 12, marginTop: 8 }}>Etapa {activeStep + 1} de {steps.length}</div>
      </AbsoluteFill>
    );
  }

  return (
    <AbsoluteFill style={{ padding: 28, backgroundColor: '#fff8f1', color: '#493931', fontFamily: 'Inter, sans-serif' }}>
      <div style={{ fontSize: 23, color: '#493931', fontFamily: 'Georgia, serif', marginBottom: 16 }}>
        Camadas de proteção · execução observada
      </div>
      <div style={{ position: 'relative', flex: 1, paddingTop: 12 }}>
        <svg width="100%" height="20" viewBox="0 0 800 20" preserveAspectRatio="none" aria-hidden="true" style={{ position: 'absolute', top: 94, left: 0 }}>
          <path d="M20 10H780" fill="none" stroke="#b0c8d3" strokeWidth="3" />
          <path d="M20 10H780" fill="none" stroke="#a0513e" strokeWidth="3" strokeDasharray="760" strokeDashoffset={760 * (1 - progress)} />
        </svg>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, minmax(0, 1fr))', gap: 10, height: '100%' }}>
          {steps.map((step, index) => {
            const backgroundColor = index === activeStep ? '#b0c8d3' : index < activeStep ? '#ecd0be' : '#f8e9df';
            return (
              <div key={step.title} style={{ position: 'relative', zIndex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', minWidth: 0, textAlign: 'center' }}>
                <div style={{ display: 'grid', width: 42, height: 42, placeItems: 'center', borderRadius: 21, backgroundColor, color: '#493931', fontSize: 16, fontWeight: 700 }}>{index + 1}</div>
                <div style={{ width: '100%', minWidth: 0, marginTop: 14, padding: '12px 8px', borderRadius: 12, backgroundColor, color: '#493931', fontSize: 14, fontWeight: 650, overflowWrap: 'anywhere' }}>{step.title}</div>
                <div style={{ width: '100%', minWidth: 0, marginTop: 8, color: '#795f54', fontSize: 12, lineHeight: 1.4, overflow: 'hidden', overflowWrap: 'anywhere', display: '-webkit-box', WebkitBoxOrient: 'vertical', WebkitLineClamp: 4 }}>{step.detail}</div>
              </div>
            );
          })}
        </div>
      </div>
      <div style={{ color: '#795f54', fontSize: 13, marginTop: 10 }}>Etapa {activeStep + 1} de {steps.length}</div>
    </AbsoluteFill>
  );
}
