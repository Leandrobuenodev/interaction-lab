import { useEffect, useMemo, useRef, useState } from 'react';
import type { MouseEvent } from 'react';
import { Player, type PlayerRef } from '@remotion/player';
import type { FunctionCallingRunResponse } from '../../lib/api';
import { FunctionCallingComposition } from './FunctionCallingComposition';

const durationInFrames = 180;

export function FunctionCallingFlow({ run }: { run: FunctionCallingRunResponse }) {
  const playerRef = useRef<PlayerRef>(null);
  const [reducedMotion, setReducedMotion] = useState(false);
  const [compactLayout, setCompactLayout] = useState(false);
  const inputProps = useMemo(() => ({ run, compactLayout }), [run, compactLayout]);

  useEffect(() => {
    const motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)');
    const layoutPreference = window.matchMedia('(max-width: 620px)');
    const updateMotion = () => {
      setReducedMotion(motionPreference.matches);
      if (motionPreference.matches) playerRef.current?.seekTo(durationInFrames - 1);
    };
    const updateLayout = () => setCompactLayout(layoutPreference.matches);
    updateMotion();
    updateLayout();
    motionPreference.addEventListener('change', updateMotion);
    layoutPreference.addEventListener('change', updateLayout);
    return () => {
      motionPreference.removeEventListener('change', updateMotion);
      layoutPreference.removeEventListener('change', updateLayout);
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
          component={FunctionCallingComposition}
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
