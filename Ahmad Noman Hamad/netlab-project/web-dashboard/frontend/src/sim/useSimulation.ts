// Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
import { useEffect, useMemo, useRef, useState } from 'react';
import { SimEngine, type FailMode } from './engine';

export function useSimulation(enabled: boolean) {
  const ref = useRef<SimEngine>(new SimEngine());
  const [, setV] = useState(0);
  useEffect(() => {
    if (!enabled) return;
    const id = window.setInterval(() => {
      const e = ref.current;
      const before = e.version;
      e.advance(Date.now());
      if (e.version !== before) setV(e.version);
    }, 50);
    return () => window.clearInterval(id);
  }, [enabled]);
  const bump = () => setV((v) => v + 1);
  const actions = useMemo(() => ({
    startPing: () => { ref.current.startPing(Date.now()); bump(); },
    stopPing: () => { ref.current.stopPing(Date.now()); bump(); },
    cut: (mode: FailMode) => { ref.current.cut(Date.now(), mode); bump(); },
    restore: () => { ref.current.restore(Date.now()); bump(); },
    reset: () => { ref.current.reset(Date.now()); bump(); },
    play: (mode: FailMode) => { ref.current.playScenario(Date.now(), mode); bump(); },
  }), []);
  return { engine: ref.current, actions };
}
