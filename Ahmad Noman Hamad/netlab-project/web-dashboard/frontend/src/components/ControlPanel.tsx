// Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
// Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
import { Activity, FlaskConical, Play, Power, RefreshCw, RotateCcw, Scissors, Square, Terminal, Wrench, Zap } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { useT } from '../i18n';
import type { Session } from '../session';
import type { FailMode } from '../sim/engine';
import { Button, ConfirmDialog, Panel } from './ui';

export default function ControlPanel({ s, big = false }: { s: Session; big?: boolean }) {
  const { t } = useT();
  const [mode, setMode] = useState<FailMode>('link');
  const [capture, setCapture] = useState(false);
  const [confirm, setConfirm] = useState<null | 'stop' | 'restart'>(null);
  const [pending, setPending] = useState<string | null>(null);
  const [showLog, setShowLog] = useState(false);
  const logRef = useRef<HTMLPreElement>(null);
  const run = (key: string, fn: () => Promise<void>) => async () => { setPending(key); try { await fn(); } finally { setPending(null); } };
  const live = !s.simulated;
  const elapsed = useElapsed(s.ops?.current?.started ?? null);

  useEffect(() => { if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight; }, [s.oplog.length, showLog]);

  const lifecycleNote = s.simulated ? 'Live Mode only — the real lab lifecycle is never simulated' : undefined;
  return (
    <Panel title={t('controls')} icon={<Wrench size={16} className="text-cyan-400" />}
      right={s.busy ? <span className="flex items-center gap-1.5 rounded-md bg-amber-500/15 px-2 py-0.5 text-xs text-amber-300">
        <span className="h-2 w-2 animate-pulse rounded-full bg-amber-400" />{t('busy')}: {s.busy}{elapsed && ` · ${elapsed}`}</span> : null}>
      <div className="space-y-4">
        {!big && (
          <Group label={t('lifecycle')}>
            <Button icon={<Power size={16} />} tone="green" disabled={!s.can.startNet} title={lifecycleNote} busy={pending === 'start'} onClick={run('start', s.actions.startNet)}>{t('startNet')}</Button>
            <Button icon={<Square size={16} />} tone="red" disabled={!s.can.stopNet} title={lifecycleNote} onClick={() => setConfirm('stop')}>{t('stopNet')}</Button>
            <Button icon={<RefreshCw size={16} />} tone="amber" disabled={!s.can.restartNet} title={lifecycleNote} onClick={() => setConfirm('restart')}>{t('restartNet')}</Button>
          </Group>
        )}
        <Group label={t('traffic')}>
          <Button big={big} icon={<Activity size={big ? 22 : 16} />} tone="cyan" disabled={!s.can.startPing} busy={pending === 'pingstart'} onClick={run('pingstart', s.actions.startPing)}>{t('startPing')}</Button>
          <Button big={big} icon={<Square size={big ? 22 : 16} />} disabled={!s.can.stopPing} busy={pending === 'pingstop'} onClick={run('pingstop', s.actions.stopPing)}>{t('stopPing')}</Button>
        </Group>
        <div>
          <div className="mb-1.5 text-[11px] uppercase tracking-wider text-slate-500">{t('failure')}</div>
          <div className="mb-2 flex flex-wrap gap-2 text-xs" role="radiogroup" aria-label={t('failureMode')}>
            {(['link', 'silent'] as const).map((m) => (
              <label key={m} className={`flex cursor-pointer items-center gap-1.5 rounded-md border px-2 py-1 ${mode === m ? 'border-cyan-500/60 bg-cyan-500/10 text-cyan-100' : 'border-[#1e2a44] text-slate-400'}`}>
                <input type="radio" className="accent-cyan-400" checked={mode === m} onChange={() => setMode(m)} />
                {m === 'link' ? t('physical') : t('silent')}
              </label>
            ))}
          </div>
          <div className={`grid gap-2 ${big ? 'grid-cols-1' : 'grid-cols-2'}`}>
            <Button big={big} icon={<Scissors size={big ? 24 : 16} />} tone="red" disabled={!s.can.cut} busy={pending === 'cut'} onClick={run('cut', () => s.actions.cut(mode))}>{t('cutLink')}</Button>
            <Button big={big} icon={<Zap size={big ? 24 : 16} />} tone="green" disabled={!s.can.restore} busy={pending === 'restore'} onClick={run('restore', s.actions.restore)}>{t('restoreLink')}</Button>
          </div>
        </div>
        <Group label={t('experiments')}>
          <Button big={big} icon={<FlaskConical size={big ? 22 : 16} />} tone="amber" disabled={!s.can.experiment} busy={pending === 'exl'} onClick={run('exl', () => s.actions.experiment('link', capture))}>
            {s.simulated ? `${t('autoScenario')} · ${t('physical').split(' (')[0]}` : t('runLinkExp')}</Button>
          <Button big={big} icon={<FlaskConical size={big ? 22 : 16} />} tone="amber" disabled={!s.can.experiment} busy={pending === 'exs'} onClick={run('exs', () => s.actions.experiment('silent', capture))}>
            {s.simulated ? `${t('autoScenario')} · ${t('silent').split(' (')[0]}` : t('runSilentExp')}</Button>
          <Button big={big} icon={<RotateCcw size={big ? 22 : 16} />} disabled={!s.can.reset} busy={pending === 'reset'} onClick={run('reset', s.actions.reset)}>{t('resetExp')}</Button>
        </Group>
        {live && !big && (
          <label className="flex items-center gap-2 text-xs text-slate-400">
            <input type="checkbox" className="accent-cyan-400" checked={capture} onChange={(e) => setCapture(e.target.checked)} />{t('capture')}
            <span className="text-slate-600">— scripts/failover.sh --capture</span>
          </label>
        )}
        {live && s.ops?.last && !big && (
          <div className={`rounded-lg border px-3 py-2 text-xs ${s.ops.last.ok ? 'border-green-600/40 text-green-200' : 'border-red-600/40 text-red-200'}`}>
            <span className="text-slate-400">{t('lastOp')}: </span><b>{s.ops.last.name}</b> — {s.ops.last.message}
          </div>
        )}
        {live && !big && (
          <div>
            <button className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-cyan-300" onClick={() => setShowLog((v) => !v)}>
              <Terminal size={13} />{t('oplog')} ({s.oplog.length}) {showLog ? '▾' : '▸'}
            </button>
            {showLog && (
              <pre ref={logRef} dir="ltr" className="scroll-thin mono mt-2 max-h-56 overflow-auto rounded-lg border border-[#1e2a44] bg-black/50 p-2 text-[11px] leading-snug text-slate-300">
                {s.oplog.slice(-300).map((l, i) => <div key={i}><span className="text-slate-600">[{l.op}]</span> {l.line}</div>)}
                {!s.oplog.length && <span className="text-slate-600">—</span>}
              </pre>
            )}
          </div>
        )}
        {s.simulated && !big && <p className="text-[11px] text-amber-300/80"><Play size={11} className="me-1 inline" />{t('simBanner')}</p>}
      </div>
      {confirm && (
        <ConfirmDialog text={confirm === 'stop' ? t('confirmStop') : t('confirmRestart')} onCancel={() => setConfirm(null)}
          onConfirm={() => { const c = confirm; setConfirm(null); void run(c, c === 'stop' ? s.actions.stopNet : s.actions.restartNet)(); }} />
      )}
    </Panel>
  );
}

function Group({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="mb-1.5 text-[11px] uppercase tracking-wider text-slate-500">{label}</div>
      <div className="flex flex-wrap gap-2">{children}</div>
    </div>
  );
}

function useElapsed(start: number | null) {
  const [, setN] = useState(0);
  useEffect(() => { if (!start) return; const id = setInterval(() => setN((n) => n + 1), 1000); return () => clearInterval(id); }, [start]);
  if (!start) return null;
  const s = Math.max(0, Math.floor(Date.now() / 1000 - start));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}
