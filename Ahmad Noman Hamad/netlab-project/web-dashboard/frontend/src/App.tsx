// Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
// Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
import { AnimatePresence } from 'framer-motion';
import { AlertTriangle, Share2 } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { api, tokenStore, useLive } from './api';
import { AboutView, Header, Login } from './components/Chrome';
import ControlPanel from './components/ControlPanel';
import ExplanationPanel from './components/ExplanationPanel';
import Inspector from './components/Inspector';
import MetricsPanel, { EventTimeline } from './components/MetricsPanel';
import Presentation from './components/Presentation';
import ResultsView from './components/ResultsView';
import TopologyView, { type Selection } from './components/topology/TopologyView';
import { Panel, fmtTime, useToast } from './components/ui';
import { LangContext, dictionaries, type Lang, type TKey } from './i18n';
import { useSession, type Mode } from './session';

export default function App() {
  const [lang, setLang] = useState<Lang>(() => (localStorage.getItem('shiva-lang') as Lang) || 'en');
  const t = useCallback((k: TKey) => dictionaries[lang][k] ?? dictionaries.en[k], [lang]);
  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
    localStorage.setItem('shiva-lang', lang);
  }, [lang]);

  const toast = useToast();
  const [token, setToken] = useState<string | null>(tokenStore.get());
  const [authed, setAuthed] = useState(false);
  const [showLogin, setShowLogin] = useState(false);
  const [loginErr, setLoginErr] = useState<string | null>(null);
  const [loginBusy, setLoginBusy] = useState(false);
  const [mode, setMode] = useState<Mode>('simulation');
  const [tab, setTab] = useState<'dashboard' | 'results' | 'about'>('dashboard');
  const [present, setPresent] = useState(false);
  const [sel, setSel] = useState<Selection>(null);

  // verify a stored token at start-up
  useEffect(() => {
    if (!token) { setShowLogin(true); return; }
    api('/api/auth/check', { method: 'POST', body: {}, token }).then(() => { setAuthed(true); setMode('live'); })
      .catch((e) => { if (e.status === 401) tokenStore.clear(); setShowLogin(true); setLoginErr(e.status === 401 ? null : e.message); });
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const login = async (tok: string, remember: boolean) => {
    setLoginBusy(true); setLoginErr(null);
    try {
      await api('/api/auth/check', { method: 'POST', body: {}, token: tok });
      tokenStore.set(tok, remember); setToken(tok); setAuthed(true); setShowLogin(false); setMode('live');
    } catch (e) {
      setLoginErr((e as { status?: number }).status === 401 ? t('invalidToken') : (e as Error).message);
    } finally { setLoginBusy(false); }
  };
  const signOut = () => { tokenStore.clear(); setToken(null); setAuthed(false); setMode('simulation'); };

  const live = useLive(token, authed);
  useEffect(() => { if (live.conn === 'auth_failed') { setAuthed(false); setMode('simulation'); setShowLogin(true); setLoginErr(t('authFailed')); } }, [live.conn, t]);
  const s = useSession(mode, live, toast);
  const ctx = useMemo(() => ({ lang, t, setLang }), [lang, t]);

  return (
    <LangContext.Provider value={ctx}>
      <div className="grid-bg min-h-full">
        <Header p={s.project} mode={mode} setMode={setMode} conn={live.conn} lastSuccess={s.lastSuccess ?? live.state?.last_success ?? null}
          authed={authed} onSignIn={() => setShowLogin(true)} onSignOut={signOut} onPresent={() => setPresent(true)} tab={tab} setTab={setTab} />
        <div className={`px-4 py-1.5 text-center text-xs font-semibold ${s.simulated ? 'bg-amber-500/15 text-amber-200' : 'bg-cyan-500/10 text-cyan-200'}`}>
          {s.simulated ? t('simBanner') : t('liveBanner')}
          {!s.simulated && <span className="ms-2 font-normal text-slate-400">{t('lastUpdate')}: {fmtTime(live.state?.last_success ?? null)}</span>}
        </div>
        {!s.simulated && s.stale && (
          <div className="flex items-center justify-center gap-2 bg-red-500/15 px-4 py-2 text-sm text-red-200" role="alert">
            <AlertTriangle size={16} />{live.conn !== 'connected' ? t('backendOffline') : t('stale')}
            {live.state?.last_error && <span className="mono text-xs text-red-300/80">({live.state.last_error})</span>}
          </div>
        )}
        <main className="mx-auto max-w-[1800px] space-y-4 p-4">
          {tab === 'dashboard' && (
            <>
              <div className="grid gap-4 2xl:grid-cols-[1fr_440px] xl:grid-cols-[1fr_400px]">
                <Panel title={t('topology')} icon={<Share2 size={16} className="text-cyan-400" />}
                  right={!s.simulated && live.state ? <LabBadge status={s.stale ? 'UNKNOWN' : live.state.lab.status} n={live.state.lab.running} /> : null}>
                  <TopologyView topo={s.topo} view={s.view} selection={sel} onSelect={setSel} />
                  <p className="mt-2 text-[11px] text-slate-500">
                    Topology: {s.topo.source} · OSPF area {s.topo.ospf.area} · hello {s.topo.ospf.hello}s / dead {s.topo.ospf.dead}s · costs: {s.topo.costs_source ?? 'unknown'}
                  </p>
                </Panel>
                <ControlPanel s={s} />
              </div>
              <ExplanationPanel s={s} />
              <div className="grid gap-4 xl:grid-cols-[1fr_440px]">
                <MetricsPanel s={s} />
                <EventTimeline s={s} />
              </div>
            </>
          )}
          {tab === 'results' && <ResultsView authed={authed} />}
          {tab === 'about' && <AboutView p={s.project} />}
        </main>
        <footer className="py-4 text-center text-[11px] text-slate-600">Sh!Va Interactive Network Dashboard · {s.project.student_name} · {s.project.university}</footer>
        {present && <Presentation s={s} onExit={() => setPresent(false)} sel={sel} onSelect={setSel} />}
        <AnimatePresence>{sel && <Inspector key={`${sel.kind}-${sel.id}`} s={s} sel={sel} onClose={() => setSel(null)} />}</AnimatePresence>
        {showLogin && !authed && <Login onLogin={login} onSim={() => { setShowLogin(false); setMode('simulation'); }} error={loginErr} busy={loginBusy} />}
      </div>
    </LangContext.Provider>
  );
}

function LabBadge({ status, n }: { status: string; n?: number }) {
  const c = status === 'RUNNING' ? 'bg-green-500/15 text-green-300' : status === 'DEGRADED' ? 'bg-amber-500/15 text-amber-300' : status === 'UNKNOWN' ? 'bg-slate-500/15 text-slate-300' : 'bg-red-500/15 text-red-300';
  return <span className={`rounded-md px-2 py-0.5 text-xs font-bold ${c}`}>{status}{status !== 'UNKNOWN' && n != null ? ` (${n}/5)` : ''}</span>;
}
