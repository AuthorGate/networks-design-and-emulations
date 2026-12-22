// Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
// Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
import { motion } from 'framer-motion';
import { Languages, Network, X } from 'lucide-react';
import { useEffect } from 'react';
import { useT } from '../i18n';
import type { Session } from '../session';
import { Identity } from './Chrome';
import ControlPanel from './ControlPanel';
import ExplanationPanel from './ExplanationPanel';
import MetricsPanel from './MetricsPanel';
import TopologyView, { type Selection } from './topology/TopologyView';
import { SourceBadge } from './ui';

export default function Presentation({ s, onExit, sel, onSelect }: { s: Session; onExit: () => void; sel: Selection; onSelect: (x: Selection) => void }) {
  const { t, lang, setLang } = useT();
  useEffect(() => {
    void document.documentElement.requestFullscreen?.().catch(() => undefined);
    const k = (e: KeyboardEvent) => { if (e.key === 'Escape' && !document.fullscreenElement) onExit(); };
    window.addEventListener('keydown', k);
    return () => { window.removeEventListener('keydown', k); if (document.fullscreenElement) void document.exitFullscreen().catch(() => undefined); };
  }, [onExit]);
  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="grid-bg fixed inset-0 z-40 flex flex-col overflow-hidden bg-[#050810]">
      <div className="flex flex-wrap items-center gap-4 border-b border-[#1e2a44] px-6 py-3">
        <Network className="text-cyan-300" size={34} />
        <div className="me-auto">
          <div className="text-2xl font-bold text-white">{t('appName').split('Sh!Va')[0]}<span className="text-cyan-300" dir="ltr">Sh!Va</span>{t('appName').split('Sh!Va')[1]}</div>
          <div className="text-sm text-slate-400">{t('subtitle')}</div>
          <div className="mt-1"><Identity p={s.project} big /></div>
        </div>
        <SourceBadge simulated={s.simulated} />
        {!s.simulated && s.stale && <span className="rounded bg-red-500/20 px-2 py-1 text-xs text-red-300">{t('disconnected')}</span>}
        <button onClick={() => setLang(lang === 'en' ? 'ar' : 'en')} className="flex items-center gap-1 rounded-lg border border-[#26355a] px-3 py-2 text-sm text-slate-300 hover:text-cyan-200"><Languages size={16} />{t('language')}</button>
        <button onClick={onExit} className="flex items-center gap-1 rounded-lg border border-[#26355a] px-3 py-2 text-sm text-slate-300 hover:text-white"><X size={16} />{t('exitPresentation')}</button>
      </div>
      {s.simulated && <div className="bg-amber-500/15 px-6 py-1.5 text-center text-sm font-semibold text-amber-200">{t('simBanner')}</div>}
      <div className="grid min-h-0 flex-1 gap-4 p-4 xl:grid-cols-[1fr_520px]">
        <div className="flex min-h-0 flex-col gap-4">
          <div className="min-h-[380px] flex-1">
            <TopologyView topo={s.topo} view={s.view} selection={sel} onSelect={onSelect} big heightClass="h-full" />
          </div>
          <div className="scroll-thin max-h-[36vh] shrink-0 overflow-auto"><ExplanationPanel s={s} compact /></div>
        </div>
        <div className="scroll-thin flex min-h-0 flex-col gap-4 overflow-auto">
          <ControlPanel s={s} big />
          <MetricsPanel s={s} big />
        </div>
      </div>
    </motion.div>
  );
}
