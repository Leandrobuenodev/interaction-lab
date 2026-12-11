import { useEffect, useMemo, useRef, useState } from 'react';
import type { MouseEvent } from 'react';
import { Player, type PlayerRef } from '@remotion/player';
import type { ContextRunResponse } from '../../lib/api';
import { ContextAssemblyComposition } from './ContextAssemblyComposition';

const durationInFrames = 180;

export function ContextAssemblyFlow({ run }: { run: ContextRunResponse }) {
  const playerRef = useRef<PlayerRef>(null);
  const [reducedMotion, setReducedMotion] = useState(false);
  const [compactLayout, setCompactLayout] = useState(false);
  const inputProps = useMemo(() => ({ run, compactLayout }), [run, compactLayout]);

  useEffect(() => {
    const preference = window.matchMedia('(prefers-reduced-motion: reduce)');
    const compactPreference = window.matchMedia('(max-width: 620px)');
    const updatePreference = () => {
      setReducedMotion(preference.matches);
      if (preference.matches) playerRef.current?.seekTo(durationInFrames - 1);
    };
    const updateLayout = () => setCompactLayout(compactPreference.matches);
    updatePreference();
    updateLayout();
    preference.addEventListener('change', updatePreference);
    compactPreference.addEventListener('change', updateLayout);
    return () => {
      preference.removeEventListener('change', updatePreference);
      compactPreference.removeEventListener('change', updateLayout);
    };
  }, []);

  function playFlow(event: MouseEvent<HTMLButtonElement>) {
    const player = playerRef.current;
    if (!player) return;
    player.seekTo(reducedMotion ? durationInFrames - 1 : 0);
    if (!reducedMotion) player.play(event);
  }

  return (
    <div className="remotion-flow">
      <div className="remotion-player-frame">
        <Player
          ref={playerRef}
          component={ContextAssemblyComposition}
          inputProps={inputProps}
          durationInFrames={durationInFrames}
          compositionWidth={compactLayout ? 360 : 960}
          compositionHeight={compactLayout ? 600 : 340}
          fps={30}
          controls={false}
          loop={false}
          moveToBeginningWhenEnded={false}
          style={{ width: '100%', height: '100%' }}
        />
      </div>
      <button className="secondary-action" type="button" onClick={playFlow}>
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          {reducedMotion ? (
            <path d="m5 12 5 5L20 7" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
          ) : (
            <path d="M8 5v14l11-7z" fill="currentColor" />
          )}
        </svg>
        {reducedMotion ? 'Exibir fluxo concluído' : 'Reproduzir fluxo'}
      </button>
    </div>
  );
}
