// Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
// Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
import { motion } from 'framer-motion';
import { BookOpen, CheckCircle2, Circle, Eye, Loader2 } from 'lucide-react';
import { useMemo } from 'react';
import { FAILURE_STEPS, RESTORE_STEPS, useT, type Step } from '../i18n';
import type { Session } from '../session';
import type { NetEvent } from '../types';
import { Panel, SourceBadge, fmtTime } from './ui';

const FAIL_TRIGGERS = new Set(['link_cut', 'sim_cut', 'exp_link_down']);
const RESTORE_TRIGGERS = new Set(['link_restore', 'sim_restore', 'exp_link_up', 'auto_restore']);

export function storyOf(events: NetEvent[]) {
  let trigger: NetEvent | null = null;
  for (let i = events.length - 1; i >= 0; i--) {
    const k = events[i].kind;
    if (FAIL_TRIGGERS.has(k) || RESTORE_TRIGGERS.has(k)) { trigger = events[i]; break; }
    if (k === 'sim_reset') break;
  }
  if (!trigger) return { kind: 'idle' as const, steps: [] as Step[], done: [] as boolean[], since: null as NetEvent | null };
  const steps = FAIL_TRIGGERS.has(trigger.kind) ? FAILURE_STEPS : RESTORE_STEPS;
  const after = events.filter((e) => e.ts >= trigger!.ts - 0.5);
  const done = steps.map((s) => after.some((e) => s.proof.includes(e.kind)));
  // a later step proven implies the earlier theory steps happened too
  for (let i = done.length - 2; i >= 0; i--) if (done[i + 1]) done[i] = true;
  return { kind: FAIL_TRIGGERS.has(trigger.kind) ? ('failure' as const) : ('restore' as const), steps, done, since: trigger };
}

export default function ExplanationPanel({ s, compact = false }: { s: Session; compact?: boolean }) {
  const { t, lang } = useT();
  const story = useMemo(() => storyOf(s.events), [s.events]);
  const current = story.done.findIndex((d) => !d);
  const observed = useMemo(() => {
    const since = story.since ? story.since.ts - 0.5 : 0;
    return s.events.filter((e) => e.ts >= since && !['op_start', 'collector_start'].includes(e.kind)).slice(-(compact ? 8 : 40));
  }, [s.events, story.since, compact]);

  return (
    <Panel title={t('explanation')} icon={<BookOpen size={16} className="text-cyan-400" />}
      right={<span className="rounded-md bg-[#16223b] px-2 py-0.5 text-xs text-slate-300">
        {story.kind === 'failure' ? t('failureStory') : story.kind === 'restore' ? t('restoreStory') : t('idleStory')}</span>}>
      <div className={`grid gap-4 ${compact ? '' : 'lg:grid-cols-2'}`}>
        <div>
          <h3 className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-violet-300">
            <BookOpen size={12} />{t('theory')}</h3>
          {story.kind === 'idle' ? (
            <p className="text-sm leading-relaxed text-slate-300">
              {lang === 'ar'
                ? 'في التشغيل الطبيعي تتبادل الموجّهات R1 وR2 وR3 رسائل OSPF Hello كل ثانية، وجميع التجاورات في حالة FULL. كلفة كل رابط 10، لذا يكون أقصر مسار من PC1 إلى PC2 هو PC1 ← R2 ← R3 ← PC2 (كلفة 10 بين الموجّهين)، بينما يبقى المسار عبر R1 (كلفة 20) بديلاً احتياطياً. اقطع رابط R2-R3 لمشاهدة التحويل.'
                : 'In normal operation R1, R2 and R3 exchange OSPF Hellos every second and every adjacency is FULL. Every link costs 10, so the shortest path from PC1 to PC2 is PC1 → R2 → R3 → PC2 (cost 10 between the routers), while the path through R1 (cost 20) stays as a standby alternative. Cut the R2-R3 link to watch the failover.'}
            </p>
          ) : (
            <ol className="space-y-1.5">
              {story.steps.map((st, i) => {
                const done = story.done[i]; const active = i === current;
                return (
                  <motion.li key={i} layout initial={false} animate={{ opacity: done || active ? 1 : 0.55 }}
                    className={`rounded-lg border p-2 ${active ? 'border-cyan-500/50 bg-cyan-500/5' : done ? 'border-green-700/30 bg-green-500/5' : 'border-[#1e2a44]'}`}>
                    <div className="flex items-center gap-2 text-sm font-medium text-slate-100">
                      {done ? <CheckCircle2 size={15} className="shrink-0 text-green-400" /> : active ? <Loader2 size={15} className="shrink-0 animate-spin text-cyan-400" /> : <Circle size={15} className="shrink-0 text-slate-600" />}
                      {st.title[lang]}
                    </div>
                    {(!compact || active) && <p className="mt-1 ps-6 text-xs leading-relaxed text-slate-400">{st.body[lang]}</p>}
                  </motion.li>
                );
              })}
            </ol>
          )}
          <p className="mt-2 text-[10px] text-slate-500">
            {lang === 'ar' ? 'تكتمل الخطوة (✓) فقط عند رصد حدث يثبتها.' : 'A step is ticked (✓) only when an event that proves it has been observed.'}
          </p>
        </div>
        <div>
          <h3 className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-cyan-300">
            <Eye size={12} />{s.simulated ? t('observedSim') : t('observedLive')}<SourceBadge simulated={s.simulated} /></h3>
          <ul className={`scroll-thin space-y-1 overflow-auto pe-1 ${compact ? 'max-h-60' : 'max-h-[420px]'}`} dir="ltr">
            {observed.length === 0 && <li className="text-sm text-slate-500">{t('noEvents')}</li>}
            {observed.map((e) => <EventRow key={e.id} e={e} />)}
          </ul>
        </div>
      </div>
    </Panel>
  );
}

const sevColor = { info: 'bg-slate-500', ok: 'bg-green-500', warn: 'bg-amber-500', error: 'bg-red-500' } as const;

export function EventRow({ e }: { e: NetEvent }) {
  const { t } = useT();
  const src = { simulated: t('srcSim'), observed: t('srcObs'), operation: t('srcOp'), experiment: t('srcExp') }[e.source];
  return (
    <motion.li initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} className="flex gap-2 rounded-md border border-[#18233b] bg-[#0a111e] px-2 py-1.5 text-xs">
      <span className={`mt-1 h-2 w-2 shrink-0 rounded-full ${sevColor[e.severity]}`} aria-label={e.severity} />
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-x-2 text-[10px] text-slate-500">
          <span className="mono">{fmtTime(e.ts)}</span><span className="uppercase">{src}</span><span className="mono">{e.kind}</span>
        </div>
        <div className="break-words text-slate-200">{e.message}</div>
      </div>
    </motion.li>
  );
}
