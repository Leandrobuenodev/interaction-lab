import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from 'remotion';
import type { FunctionCallingRunResponse } from '../../lib/api';

type FunctionCallingCompositionProps = {
  run: FunctionCallingRunResponse;
  compactLayout: boolean;
};

export function FunctionCallingComposition({ run, compactLayout }: FunctionCallingCompositionProps) {
  const frame = useCurrentFrame();
  const activeStep = Math.min(4, Math.floor(frame / 36));
  const progress = interpolate(frame, [0, 179], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.out(Easing.quad),
  });
  const firstCall = run.tool_events[0];
  const summary = (value: unknown, maxLength = 78) => {
    const serialized = typeof value === 'string' ? value : JSON.stringify(value);
    return serialized && serialized.length > maxLength ? `${serialized.slice(0, maxLength)}…` : serialized || 'Sem conteúdo.';
  };
  const steps = [
    { title: 'Solicitação do usuário', detail: run.question },
    {
      title: 'Tool call do Qwen',
      detail: firstCall ? `${firstCall.tool_name} · ${summary(firstCall.arguments, 66)}` : 'Nenhuma ferramenta foi solicitada.',
    },
    {
      title: 'Validação no backend',
      detail: firstCall ? `${firstCall.validation_status} · ${run.tool_events.length} chamada(s)` : 'Nenhum argumento recebido.',
    },
    {
      title: 'Resultado da função',
      detail: firstCall ? summary(firstCall.result, 88) : 'Nenhuma função foi executada.',
    },
    { title: 'Resposta final', detail: run.response ? summary(run.response, 90) : `Status: ${run.status}.` },
  ];

  if (compactLayout) {
    return (
      <AbsoluteFill
        style={{ padding: 18, backgroundColor: '#fff8f1', color: '#493931', fontFamily: 'Inter, sans-serif' }}
      >
        <div style={{ fontSize: 19, color: '#493931', fontFamily: 'Georgia, serif', marginBottom: 10 }}>
          Tool Calling · execução real
        </div>
        <div style={{ position: 'relative', display: 'grid', gridTemplateRows: 'repeat(5, 1fr)', gap: 5, flex: 1 }}>
          <svg
            width="20"
            height="100%"
            viewBox="0 0 20 560"
            preserveAspectRatio="none"
            aria-hidden="true"
            style={{ position: 'absolute', top: 0, left: 2 }}
          >
            <path d="M10 24V536" fill="none" stroke="#b0c8d3" strokeWidth="3" />
            <path
              d="M10 24V536"
              fill="none"
              stroke="#a0513e"
              strokeWidth="3"
              strokeDasharray="512"
              strokeDashoffset={512 * (1 - progress)}
            />
          </svg>
          {steps.map((step, index) => {
            const backgroundColor = index === activeStep ? '#b0c8d3' : index < activeStep ? '#ecd0be' : '#f8e9df';
            return (
              <div
                key={step.title}
                style={{
                  position: 'relative',
                  minWidth: 0,
                  display: 'grid',
                  gridTemplateColumns: '28px 1fr',
                  alignItems: 'center',
                  gap: 8,
                  padding: '5px 8px',
                  borderRadius: 11,
                  backgroundColor,
                }}
              >
                <div style={{ display: 'grid', width: 24, height: 24, placeItems: 'center', borderRadius: 12, fontSize: 12, fontWeight: 700 }}>
                  {index + 1}
                </div>
                <div>
                  <div style={{ fontSize: 12, fontWeight: 700, lineHeight: 1.25 }}>{step.title}</div>
                  <div style={{ color: '#795f54', fontSize: 10.5, lineHeight: 1.25, marginTop: 2, overflowWrap: 'anywhere' }}>{step.detail}</div>
                </div>
              </div>
            );
          })}
        </div>
        <div style={{ color: '#795f54', fontSize: 12, marginTop: 8 }}>Etapa {activeStep + 1} de 5</div>
      </AbsoluteFill>
    );
  }

  return (
    <AbsoluteFill
      style={{ padding: 28, backgroundColor: '#fff8f1', color: '#493931', fontFamily: 'Inter, sans-serif' }}
    >
      <div style={{ fontSize: 23, color: '#493931', fontFamily: 'Georgia, serif', marginBottom: 16 }}>
        Function &amp; Tool Calling · execução real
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
              <div key={step.title} style={{ position: 'relative', zIndex: 1, display: 'flex', minWidth: 0, flexDirection: 'column', alignItems: 'center', textAlign: 'center' }}>
                <div style={{ display: 'grid', width: 42, height: 42, placeItems: 'center', borderRadius: 21, backgroundColor, color: '#493931', fontSize: 16, fontWeight: 700 }}>{index + 1}</div>
                <div style={{ width: '100%', minWidth: 0, marginTop: 14, padding: '12px 8px', borderRadius: 12, backgroundColor, color: '#493931', fontSize: 14, fontWeight: 650, overflowWrap: 'anywhere' }}>{step.title}</div>
                <div style={{ width: '100%', minWidth: 0, marginTop: 8, color: '#795f54', fontSize: 12, lineHeight: 1.4, overflow: 'hidden', overflowWrap: 'anywhere', display: '-webkit-box', WebkitBoxOrient: 'vertical', WebkitLineClamp: 4 }}>{step.detail}</div>
              </div>
            );
          })}
        </div>
      </div>
      <div style={{ color: '#795f54', fontSize: 13, marginTop: 10 }}>Etapa {activeStep + 1} de 5</div>
    </AbsoluteFill>
  );
}
