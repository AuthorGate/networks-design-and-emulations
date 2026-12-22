// Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
// Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
import { motion } from 'framer-motion';
import { GraduationCap, KeyRound, Languages, LogIn, LogOut, MonitorPlay, Network, ShieldCheck, Wifi, WifiOff } from 'lucide-react';
import { useState } from 'react';
import type { ConnStatus } from '../api';
import { useT } from '../i18n';
import type { Mode } from '../session';
import type { Project } from '../types';
import { Button, Panel, fmtTime } from './ui';

export function Identity({ p, big = false }: { p: Project; big?: boolean }) {
  const { t, lang } = useT();
  const uni = lang === 'ar' ? 'جامعة النجاح الوطنية' : p.university;
  const major = lang === 'ar' ? 'أمن الشبكات والمعلومات' : p.major;
  return (
    <div className={`flex flex-wrap items-center gap-x-4 gap-y-0.5 ${big ? 'text-base' : 'text-xs'} text-slate-300`}>
      <span>{t('student')}: <span className="identity-name" dir="ltr">{p.student_name}</span></span>
      <span>{t('major')}: {major}</span>
      <span className="flex items-center gap-1"><GraduationCap size={big ? 16 : 13} className="text-cyan-400" />{uni}</span>
      <span>{t('supervisor')}: <span className="identity-name" dir="ltr">{p.supervisor}</span></span>
    </div>
  );
}

export function Header({ p, mode, setMode, conn, lastSuccess, authed, onSignIn, onSignOut, onPresent, tab, setTab }: {
  p: Project; mode: Mode; setMode: (m: Mode) => void; conn: ConnStatus; lastSuccess: number | null; authed: boolean;
  onSignIn: () => void; onSignOut: () => void; onPresent: () => void; tab: string; setTab: (t: 'dashboard' | 'results' | 'about') => void;
}) {
  const { t, lang, setLang } = useT();
  const connColor = conn === 'connected' ? 'text-green-400' : conn === 'connecting' ? 'text-amber-300' : 'text-red-400';
  const connText = { idle: t('disconnected'), connecting: t('connecting'), connected: t('connected'), disconnected: t('disconnected'), auth_failed: t('authFailed') }[conn];
  return (
    <header className="border-b border-[#1e2a44] bg-[#070b14]/95 backdrop-blur">
      <div className="mx-auto flex max-w-[1800px] flex-wrap items-center gap-4 px-4 py-3">
        <div className="flex items-center gap-3">
          <motion.div initial={{ rotate: -20, opacity: 0 }} animate={{ rotate: 0, opacity: 1 }}
            className="flex h-11 w-11 items-center justify-center rounded-xl border border-cyan-500/40 bg-cyan-500/10 shadow-[0_0_20px_rgba(34,211,238,.25)]">
            <Network className="text-cyan-300" size={24} />
          </motion.div>
          <div>
            <h1 className="text-lg font-bold leading-tight text-white">{t('appName').split('Sh!Va')[0]}<span className="text-cyan-300" dir="ltr">Sh!Va</span>{t('appName').split('Sh!Va')[1]}</h1>
            <p className="text-xs text-slate-400">{t('subtitle')}</p>
          </div>
        </div>
        <nav className="flex gap-1 rounded-xl border border-[#1e2a44] bg-[#0b1322] p-1">
          {(['dashboard', 'results', 'about'] as const).map((k) => (
            <button key={k} onClick={() => setTab(k)} className={`rounded-lg px-3 py-1.5 text-sm ${tab === k ? 'bg-cyan-500/15 text-cyan-200' : 'text-slate-400 hover:text-slate-200'}`}>
              {k === 'dashboard' ? t('tabDashboard') : k === 'results' ? t('tabResults') : t('tabAbout')}
            </button>
          ))}
        </nav>
        <div className="ms-auto flex flex-wrap items-center gap-2">
          <div className="flex rounded-xl border border-[#1e2a44] bg-[#0b1322] p-1 text-sm" role="radiogroup" aria-label={t('mode')}>
            <button onClick={() => setMode('simulation')} className={`rounded-lg px-3 py-1 ${mode === 'simulation' ? 'bg-amber-500/20 text-amber-200' : 'text-slate-400'}`}>{t('simulation')}</button>
            <button onClick={() => (authed ? setMode('live') : onSignIn())} className={`rounded-lg px-3 py-1 ${mode === 'live' ? 'bg-cyan-500/20 text-cyan-200' : 'text-slate-400'}`}>{t('live')}</button>
          </div>
          {authed && (
            <div className={`flex items-center gap-1.5 rounded-lg border border-[#1e2a44] px-2 py-1 text-xs ${connColor}`} title={`${t('lastUpdate')}: ${fmtTime(lastSuccess)}`}>
              {conn === 'connected' ? <Wifi size={14} /> : <WifiOff size={14} />}{connText}
              <span className="text-slate-500">· {fmtTime(lastSuccess).split('.')[0]}</span>
            </div>
          )}
          <Button onClick={() => setLang(lang === 'en' ? 'ar' : 'en')} icon={<Languages size={15} />}>{t('language')}</Button>
          <Button tone="cyan" onClick={onPresent} icon={<MonitorPlay size={15} />}>{t('presentation')}</Button>
          {authed ? <Button onClick={onSignOut} icon={<LogOut size={15} />}>{t('signOut')}</Button>
            : <Button tone="cyan" onClick={onSignIn} icon={<LogIn size={15} />}>{t('login')}</Button>}
        </div>
      </div>
      <div className="mx-auto max-w-[1800px] px-4 pb-2"><Identity p={p} /></div>
    </header>
  );
}

export function Login({ onLogin, onSim, error, busy }: { onLogin: (tok: string, remember: boolean) => void; onSim: () => void; error: string | null; busy: boolean }) {
  const { t, lang, setLang } = useT();
  const [tok, setTok] = useState('');
  const [remember, setRemember] = useState(false);
  return (
    <div className="fixed inset-0 z-[80] flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
      <motion.form initial={{ y: 20, opacity: 0 }} animate={{ y: 0, opacity: 1 }} className="panel w-full max-w-md p-6"
        onSubmit={(e) => { e.preventDefault(); if (tok.trim()) onLogin(tok.trim(), remember); }}>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-lg font-semibold text-white"><ShieldCheck className="text-cyan-400" />{t('login')}</h2>
          <button type="button" onClick={() => setLang(lang === 'en' ? 'ar' : 'en')} className="text-xs text-slate-400 hover:text-cyan-300">{t('language')}</button>
        </div>
        <label className="mb-1 block text-sm text-slate-300" htmlFor="tok">{t('tokenLabel')}</label>
        <div className="flex items-center gap-2 rounded-lg border border-[#26355a] bg-[#0b1322] px-3">
          <KeyRound size={16} className="text-slate-500" />
          <input id="tok" type="password" autoComplete="off" value={tok} onChange={(e) => setTok(e.target.value)} dir="ltr"
            className="mono w-full bg-transparent py-2.5 text-sm text-white outline-none" placeholder="••••••••••••••••" autoFocus />
        </div>
        <p className="mt-1.5 text-[11px] text-slate-500">{t('tokenHelp')}</p>
        <label className="mt-3 flex items-center gap-2 text-xs text-slate-400">
          <input type="checkbox" className="accent-cyan-400" checked={remember} onChange={(e) => setRemember(e.target.checked)} />
          {lang === 'ar' ? 'تذكّر على هذا المتصفح' : 'Remember on this browser'}
        </label>
        {error && <p className="mt-3 rounded-md bg-red-500/10 p-2 text-sm text-red-300">{error}</p>}
        <div className="mt-5 flex flex-col gap-2">
          <Button tone="cyan" busy={busy} icon={<LogIn size={16} />} onClick={() => tok.trim() && onLogin(tok.trim(), remember)}>{t('login')}</Button>
          <Button onClick={onSim}>{t('continueSim')}</Button>
        </div>
      </motion.form>
    </div>
  );
}

export function AboutView({ p }: { p: Project }) {
  const { t, lang } = useT();
  const steps = lang === 'ar' ? [
    'على Ubuntu: شغّل ./web-dashboard/start.sh وانسخ رمز الوصول المطبوع.',
    'على Windows: افتح PowerShell ونفّذ أمر نفق SSH المطبوع، ثم افتح http://127.0.0.1:8088 في المتصفح.',
    'سجّل الدخول بالرمز، واختر الوضع المباشر، وتأكد أن حالة المختبر RUNNING (5/5) وأن جميع الروابط خضراء.',
    'اضغط "وضع العرض" ثم "بدء Ping المستمر" — تتحرك الحزم على المسار PC1 ← R2 ← R3 ← PC2.',
    'اختر "فيزيائي" واضغط "قطع رابط R2-R3": يتحول الرابط إلى الأحمر، وتظهر الأحداث المرصودة وخطوات الشرح، وينتقل المسار المقاس إلى PC1 ← R2 ← R1 ← R3 ← PC2.',
    'اضغط "استعادة رابط R2-R3": يتحقق الخادم من عودة التجاور FULL ومن جدول التمرير قبل رسم المسار الأساسي مجدداً.',
    'كرّر مع "صامت" لإظهار دور مؤقت Dead (4 ثوانٍ) ومدة الانقطاع الأطول.',
    'اختيارياً: شغّل تجربة الرابط المؤتمتة (scripts/failover.sh) ثم افتح "النتائج والأدلة" لعرض النتائج المقاسة وتصديرها.',
    'في حال عدم توفر المختبر: استخدم وضع المحاكاة، فكل القيم فيه موسومة بأنها محاكاة.',
  ] : [
    'On Ubuntu: run ./web-dashboard/start.sh and copy the access token it prints.',
    'On Windows: open PowerShell, run the printed SSH tunnel command, then browse to http://127.0.0.1:8088.',
    'Sign in with the token, choose Live, and confirm the lab is RUNNING (5/5) with all links green.',
    'Click Presentation, then Start Continuous Ping — packets move along PC1 → R2 → R3 → PC2.',
    'Choose "Physical" and click Cut R2-R3 Link: the link turns red, observed events and the explanation steps appear, and the measured path moves to PC1 → R2 → R1 → R3 → PC2.',
    'Click Restore R2-R3 Link: the backend verifies OSPF FULL and the FIB before the primary path is drawn again.',
    'Repeat with "Silent" to show the 4 s Dead timer and the longer outage.',
    'Optionally run the automated Link Failure Experiment (scripts/failover.sh) and open Results & Evidence to show and export the measured results.',
    'If the lab is unavailable, use Simulation Mode — every value there is labelled SIMULATED.',
  ];
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Panel title={t('aboutTitle')}>
        <div className="space-y-3 text-sm text-slate-300">
          <p className="text-base font-semibold text-white">{t('appName')}</p>
          <p>{t('subtitle')}</p>
          <Identity p={p} big />
          <p>{lang === 'ar'
            ? 'امتداد ويب مستقل لمشروع Sh!Va Network Automation Lab (netlab + containerlab + FRRouting + OSPF). يعيد استخدام سكربتات المشروع الحالية وبياناته وأدلته دون تعديلها.'
            : 'An independent web extension of the Sh!Va Network Automation Lab (netlab + containerlab + FRRouting + OSPF). It reuses the project\'s existing scripts, data model and evidence without modifying them.'}</p>
          <ul className="list-disc space-y-1 ps-5 text-xs text-slate-400">
            <li>Frontend: React + TypeScript, Vite, React Flow, Tailwind CSS, Framer Motion, Lucide, Recharts</li>
            <li>Backend: Python FastAPI + WebSocket on the Ubuntu VM, bound to 127.0.0.1, token-authenticated, allowlisted operations only</li>
            <li>Topology source: results/netlab-nodes.json (netlab inspect); OSPF costs read live from FRR</li>
            <li>Lab operations: scripts/start.sh, stop.sh, restart.sh, failover.sh, tools/icmp_probe.py</li>
          </ul>
        </div>
      </Panel>
      <Panel title={t('demoProcedure')}>
        <ol className="list-decimal space-y-2 ps-5 text-sm text-slate-300">{steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
      </Panel>
    </div>
  );
}
