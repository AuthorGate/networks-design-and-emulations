// Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
// Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
import { AnimatePresence, motion } from 'framer-motion';
import { AlertTriangle, CheckCircle2, Info, XCircle } from 'lucide-react';
import { createContext, useCallback, useContext, useState, type ReactNode } from 'react';
import { useT } from '../i18n';

export function Panel({ title, icon, right, children, className = '' }: { title?: ReactNode; icon?: ReactNode; right?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`panel p-4 ${className}`}>
      {(title || right) && (
        <header className="mb-3 flex items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 text-sm font-semibold tracking-wide text-slate-100">{icon}{title}</h2>
          {right}
        </header>
      )}
      {children}
    </section>
  );
}

export function SourceBadge({ simulated }: { simulated: boolean }) {
  const { t } = useT();
  return simulated
    ? <span className="rounded px-1.5 py-px text-[10px] font-bold tracking-wider text-amber-300 ring-1 ring-amber-500/40 bg-amber-500/10">{t('simulated')}</span>
    : <span className="rounded px-1.5 py-px text-[10px] font-bold tracking-wider text-cyan-300 ring-1 ring-cyan-500/40 bg-cyan-500/10">{t('liveTag')}</span>;
}

type Tone = 'cyan' | 'red' | 'green' | 'amber' | 'slate';
const tones: Record<Tone, string> = {
  cyan: 'border-cyan-500/50 bg-cyan-500/10 text-cyan-100 hover:bg-cyan-500/20',
  red: 'border-red-500/60 bg-red-500/15 text-red-100 hover:bg-red-500/25',
  green: 'border-green-500/60 bg-green-500/15 text-green-100 hover:bg-green-500/25',
  amber: 'border-amber-500/60 bg-amber-500/15 text-amber-100 hover:bg-amber-500/25',
  slate: 'border-[#26355a] bg-[#111a2e] text-slate-200 hover:bg-[#16223b]',
};

export function Button({ tone = 'slate', icon, children, onClick, disabled, title, big, busy, className = '' }: {
  tone?: Tone; icon?: ReactNode; children: ReactNode; onClick?: () => void; disabled?: boolean; title?: string; big?: boolean; busy?: boolean; className?: string;
}) {
  return (
    <button type="button" onClick={onClick} disabled={disabled || busy} title={title}
      className={`flex items-center justify-center gap-2 rounded-lg border font-medium transition disabled:cursor-not-allowed disabled:opacity-40
        ${big ? 'px-5 py-4 text-lg' : 'px-3 py-2 text-sm'} ${tones[tone]} ${className}`}>
      {busy ? <span className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" /> : icon}
      <span>{children}</span>
    </button>
  );
}

export function Tile({ label, value, unit, sub, tone = 'slate', simulated, big }: {
  label: string; value: ReactNode; unit?: string; sub?: ReactNode; tone?: 'slate' | 'green' | 'red' | 'amber' | 'cyan'; simulated: boolean; big?: boolean;
}) {
  const c = { slate: 'text-slate-100', green: 'text-green-400', red: 'text-red-400', amber: 'text-amber-300', cyan: 'text-cyan-300' }[tone];
  return (
    <div className="rounded-xl border border-[#1e2a44] bg-[#0b1322] p-3">
      <div className="flex items-center justify-between gap-1">
        <span className="text-[11px] uppercase tracking-wider text-slate-400">{label}</span>
        <span className={`text-[9px] font-bold ${simulated ? 'text-amber-400' : 'text-cyan-400'}`}>{simulated ? 'SIM' : 'LIVE'}</span>
      </div>
      <div className={`mt-1 font-semibold tabular-nums ${c} ${big ? 'text-3xl' : 'text-xl'}`}>
        {value}{unit && <span className="ms-1 text-xs font-normal text-slate-400">{unit}</span>}
      </div>
      {sub && <div className="mt-0.5 text-[11px] text-slate-500">{sub}</div>}
    </div>
  );
}

interface Toast { id: number; tone: 'ok' | 'error' | 'info' | 'warn'; text: string }
const ToastCtx = createContext<(tone: Toast['tone'], text: string) => void>(() => undefined);
export const useToast = () => useContext(ToastCtx);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Toast[]>([]);
  const push = useCallback((tone: Toast['tone'], text: string) => {
    const id = Date.now() + Math.random();
    setItems((x) => [...x.slice(-3), { id, tone, text }]);
    setTimeout(() => setItems((x) => x.filter((i) => i.id !== id)), tone === 'error' ? 9000 : 5000);
  }, []);
  const icon = { ok: <CheckCircle2 size={16} className="text-green-400" />, error: <XCircle size={16} className="text-red-400" />,
    info: <Info size={16} className="text-cyan-400" />, warn: <AlertTriangle size={16} className="text-amber-400" /> };
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="fixed bottom-4 end-4 z-[100] flex w-96 max-w-[90vw] flex-col gap-2" role="status" aria-live="polite">
        <AnimatePresence>
          {items.map((i) => (
            <motion.div key={i.id} initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, x: 40 }}
              className="flex items-start gap-2 rounded-lg border border-[#26355a] bg-[#0d1626] p-3 text-sm text-slate-100 shadow-xl">
              {icon[i.tone]}<span className="break-words">{i.text}</span>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </ToastCtx.Provider>
  );
}

export function ConfirmDialog({ text, onConfirm, onCancel }: { text: string; onConfirm: () => void; onCancel: () => void }) {
  const { t } = useT();
  return (
    <div className="fixed inset-0 z-[90] flex items-center justify-center bg-black/60 p-4" role="dialog" aria-modal>
      <motion.div initial={{ scale: 0.95, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} className="panel w-full max-w-md p-5">
        <p className="mb-4 text-slate-100">{text}</p>
        <div className="flex justify-end gap-2">
          <Button onClick={onCancel}>{t('cancel')}</Button>
          <Button tone="red" onClick={onConfirm}>{t('confirm')}</Button>
        </div>
      </motion.div>
    </div>
  );
}

export const fmtMs = (v: number | null | undefined, digits = 0) => (v == null ? '—' : v >= 10000 ? `${(v / 1000).toFixed(1)} s` : `${v.toFixed(digits)} ms`);
export const fmtTime = (ts: number | null | undefined) => (ts ? new Date(ts * 1000).toLocaleTimeString([], { hour12: false }) + '.' + String(Math.floor((ts % 1) * 1000)).padStart(3, '0') : '—');
