// Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
// Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
import { ClipboardCheck, Download, FileSearch, FlaskConical, Radio } from 'lucide-react';
import { useEffect, useMemo, useState, type ReactNode } from 'react';
import { Bar, BarChart, CartesianGrid, ComposedChart, LabelList, Line, ResponsiveContainer, Scatter, Tooltip, XAxis, YAxis } from 'recharts';
import { api, download } from '../api';
import { useT } from '../i18n';
import type { RunDetail, RunFlat } from '../types';
import { Button, Panel, fmtMs, useToast } from './ui';

const MODE_COLOR = { link: '#0891b2', silent: '#a855f7' } as const;   // validated pair (dark surface)

/* eslint-disable @typescript-eslint/no-explicit-any */
export default function ResultsView({ authed }: { authed: boolean }) {
  const { t } = useT();
  const toast = useToast();
  const [tab, setTab] = useState<'runs' | 'qa' | 'captures'>('runs');
  const [runs, setRuns] = useState<RunFlat[] | null>(null);
  const [sel, setSel] = useState<string | null>(null);
  const [detail, setDetail] = useState<RunDetail | null>(null);
  const [qa, setQa] = useState<any>(null);
  const [caps, setCaps] = useState<any[] | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!authed) return;
    api<RunFlat[]>('/api/results/runs').then((r) => { setRuns(r); setSel(r.filter((x) => x.latest).at(-1)?.run ?? r.at(-1)?.run ?? null); })
      .catch((e) => setErr(e.message));
    api('/api/results/qa').then(setQa).catch(() => undefined);
    api<any[]>('/api/results/captures').then(setCaps).catch(() => undefined);
  }, [authed]);
  useEffect(() => { if (sel && authed) api<RunDetail>(`/api/results/runs/${sel}`).then(setDetail).catch((e) => setErr(e.message)); }, [sel, authed]);

  const dl = (path: string, name: string) => download(path, name).catch((e) => toast('error', e.message));

  if (!authed) {
    return <Panel title={t('results')}><p className="text-sm text-slate-400">Sign in to read the evidence files from the Ubuntu VM (results/, captures/). Evidence is never simulated.</p></Panel>;
  }
  const tabs = [['runs', t('runs'), <FlaskConical size={14} />], ['qa', `${t('qa')} & ${t('tests')}`, <ClipboardCheck size={14} />], ['captures', t('captures'), <Radio size={14} />]] as const;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex gap-1 rounded-xl border border-[#1e2a44] bg-[#0b1322] p-1">
          {tabs.map(([k, label, icon]) => (
            <button key={k} onClick={() => setTab(k)} className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm ${tab === k ? 'bg-cyan-500/15 text-cyan-200' : 'text-slate-400 hover:text-slate-200'}`}>{icon}{label}</button>
          ))}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button icon={<Download size={14} />} onClick={() => dl('/api/export/runs.json', 'shiva-failover-runs.json')}>{t('runs')} · JSON</Button>
          <Button icon={<Download size={14} />} onClick={() => dl('/api/export/runs.csv', 'shiva-failover-runs.csv')}>{t('runs')} · CSV</Button>
          <Button icon={<Download size={14} />} onClick={() => dl('/api/export/session.json', 'shiva-live-session.json')}>Live session · JSON</Button>
          <Button icon={<Download size={14} />} onClick={() => dl('/api/export/events.csv', 'shiva-events.csv')}>Events · CSV</Button>
          <Button icon={<Download size={14} />} onClick={() => dl('/api/export/qa.csv', 'shiva-qa.csv')}>QA · CSV</Button>
        </div>
      </div>
      {err && <p className="rounded-md bg-red-500/10 p-2 text-sm text-red-300">{err}</p>}
      {tab === 'runs' && (
        <>
          {runs && <Compare runs={runs} />}
          <Panel title={`${t('runs')} (results/failover/)`} icon={<FlaskConical size={16} className="text-cyan-400" />}>
            <RunsTable runs={runs ?? []} sel={sel} onSel={setSel} />
          </Panel>
          {detail && <RunDetailView d={detail} onExport={dl} />}
        </>
      )}
      {tab === 'qa' && qa && <QaView qa={qa} />}
      {tab === 'captures' && caps && <CapturesView caps={caps} />}
    </div>
  );
}

function median(xs: number[]) { const s = [...xs].sort((a, b) => a - b); return s.length ? s[Math.floor((s.length - 1) / 2)] : 0; }

function Compare({ runs }: { runs: RunFlat[] }) {
  const { t } = useT();
  const metrics: [keyof RunFlat, string][] = [['outage_ms', 'Connectivity outage (ms)'], ['ospf_detection_ms', 'OSPF detection (ms)'],
    ['fib_failover_ms', 'FIB failover, ip monitor (ms)'], ['fib_restore_ms', 'FIB restore after link up (ms)']];
  const n = { link: runs.filter((r) => r.mode === 'link').length, silent: runs.filter((r) => r.mode === 'silent').length };
  return (
    <Panel title={t('compare')} right={<span className="text-xs text-slate-400">median · n(link)={n.link} · n(silent)={n.silent} · measured</span>}>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" dir="ltr">
        {metrics.map(([k, label]) => {
          const data = (['link', 'silent'] as const).map((m) => ({ mode: m,
            v: +median(runs.filter((r) => r.mode === m && r[k] != null).map((r) => Number(r[k]))).toFixed(1) }));
          return (
            <div key={k} className="rounded-xl border border-[#1e2a44] bg-[#0b1322] p-2">
              <div className="mb-1 text-xs text-slate-400">{label}</div>
              <ResponsiveContainer width="100%" height={150}>
                <BarChart data={data} margin={{ top: 18, right: 8, left: -14, bottom: 0 }}>
                  <CartesianGrid stroke="#16213a" vertical={false} />
                  <XAxis dataKey="mode" tick={{ fill: '#94a3b8', fontSize: 11 }} stroke="#1e2a44" />
                  <YAxis tick={{ fill: '#64748b', fontSize: 10 }} stroke="#1e2a44" />
                  <Tooltip cursor={{ fill: 'rgba(255,255,255,0.04)' }} contentStyle={{ background: '#0d1626', border: '1px solid #26355a', fontSize: 12 }} formatter={(v: number) => [`${v} ms`, 'median']} />
                  <Bar dataKey="v" radius={[4, 4, 0, 0]} maxBarSize={48} isAnimationActive={false}
                    shape={(p: any) => <rect x={p.x} y={p.y} width={p.width} height={p.height} rx={4} fill={MODE_COLOR[p.payload.mode as 'link' | 'silent']} />}>
                    <LabelList dataKey="v" position="top" fill="#cbd5e1" fontSize={11} />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          );
        })}
      </div>
    </Panel>
  );
}

function RunsTable({ runs, sel, onSel }: { runs: RunFlat[]; sel: string | null; onSel: (r: string) => void }) {
  const { t } = useT();
  return (
    <div className="scroll-thin overflow-x-auto" dir="ltr">
      <table className="w-full text-left text-xs">
        <thead className="text-slate-400"><tr>{['Run', 'Mode', 'Sent', 'Lost', 'Loss %', 'Outage', 'OSPF detect', 'FIB failover', 'Adj. restore', 'FIB restore', 'Failover next hop', ''].map((h) => <th key={h} className="px-2 py-1.5 font-medium">{h}</th>)}</tr></thead>
        <tbody>
          {runs.map((r) => (
            <tr key={r.run} onClick={() => onSel(r.run)} className={`cursor-pointer border-t border-[#16213a] hover:bg-white/5 ${sel === r.run ? 'bg-cyan-500/10' : ''}`}>
              <td className="mono px-2 py-1 text-slate-200">{r.run}{r.latest && <span className="ms-1 rounded bg-cyan-500/20 px-1 text-[10px] text-cyan-300">{t('latest')}</span>}</td>
              <td className="px-2 py-1"><span className="inline-flex items-center gap-1"><span className="h-2 w-2 rounded-sm" style={{ background: MODE_COLOR[r.mode] }} />{r.mode}</span></td>
              <td className="mono px-2 py-1">{r.packets_sent}</td><td className="mono px-2 py-1 text-red-300">{r.packets_lost}</td>
              <td className="mono px-2 py-1">{r.loss_percent}</td><td className="mono px-2 py-1">{fmtMs(r.outage_ms, 1)}</td>
              <td className="mono px-2 py-1">{fmtMs(r.ospf_detection_ms, 1)}</td><td className="mono px-2 py-1">{fmtMs(r.fib_failover_ms, 1)}</td>
              <td className="mono px-2 py-1">{fmtMs(r.adjacency_restore_ms, 1)}</td><td className="mono px-2 py-1">{fmtMs(r.fib_restore_ms, 1)}</td>
              <td className="mono px-2 py-1 text-slate-400">{r.failover_nexthop}</td>
              <td className="px-2 py-1 text-cyan-400">{sel === r.run ? '●' : t('select')}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function RunDetailView({ d, onExport }: { d: RunDetail; onExport: (p: string, n: string) => void }) {
  const { t } = useT();
  const f = d.flat;
  const chart = useMemo(() => {
    const step = Math.max(1, Math.floor(d.probe_timeline.length / 1200));
    const lost = d.probe_timeline.filter((x) => !x.ok).map((x) => ({ t: x.t, rtt: null, lost: 0 }));
    const ok = d.probe_timeline.filter((x, i) => x.ok && i % step === 0).map((x) => ({ t: x.t, rtt: x.rtt, lost: null }));
    return [...ok, ...lost].sort((a, b) => a.t - b.t);
  }, [d]);
  const phases = ['before', 'during', 'after'] as const;
  return (
    <Panel title={<>Run <span className="mono text-cyan-300">{d.run}</span> · {f.mode}</>} icon={<FileSearch size={16} className="text-cyan-400" />}
      right={<div className="flex gap-2">
        <Button icon={<Download size={14} />} onClick={() => onExport(`/api/export/run/${d.run}.json`, `shiva-run-${d.run}.json`)}>{t('exportJson')}</Button>
        <Button icon={<Download size={14} />} onClick={() => onExport(`/api/export/run/${d.run}.csv`, `shiva-run-${d.run}-probes.csv`)}>{t('exportCsv')}</Button>
      </div>}>
      <div className="mb-4 grid gap-3 md:grid-cols-3">
        {phases.map((p) => {
          const ph = d.phases[p];
          return (
            <div key={p} className={`rounded-xl border p-3 ${p === 'during' ? 'border-amber-600/40' : 'border-[#1e2a44]'} bg-[#0b1322]`}>
              <div className="mb-1 text-xs font-semibold uppercase tracking-wider text-slate-400">{t(p)}</div>
              <div className="mono text-sm font-semibold text-cyan-300" dir="ltr">{ph.path_nodes.map((x) => x.toUpperCase()).join(' → ')}</div>
              <div className="mono mt-1 text-[11px] text-slate-400" dir="ltr">R2 FIB: {ph.r2_fib_pc2lan.split(' proto')[0]}</div>
              <details className="mt-2 text-[11px]">
                <summary className="cursor-pointer text-slate-500">traceroute / OSPF / routes</summary>
                <pre className="mono mt-1 max-h-60 overflow-auto rounded bg-black/40 p-2 text-slate-300" dir="ltr">{ph.traceroute_pc1_pc2}{'\n'}{ph.ospf_neighbors.r2}{'\n'}{ph.routes.r2}</pre>
              </details>
            </div>
          );
        })}
      </div>
      <div className="mb-2 grid grid-cols-2 gap-2 text-xs sm:grid-cols-4 lg:grid-cols-6">
        {[['Probes', `${f.packets_sent} @ ${f.probe_interval_ms} ms`], ['Lost', `${f.packets_lost} (${f.loss_percent}%)`], ['Outage', fmtMs(f.outage_ms, 1)],
          ['OSPF detect', fmtMs(f.ospf_detection_ms, 1)], ['FIB failover', fmtMs(f.fib_failover_ms, 1)], ['FIB restore', fmtMs(f.fib_restore_ms, 1)],
          ['RTT before', `${f.before_avg_rtt_ms} ms`], ['RTT during', `${f.during_avg_rtt_ms} ms`], ['RTT after', `${f.after_avg_rtt_ms} ms`],
          ['Normal next hop', f.normal_nexthop], ['Failover next hop', f.failover_nexthop], ['Duration', `${f.duration_s} s`]].map(([k, v]) => (
          <div key={k} className="rounded-lg border border-[#1e2a44] bg-[#0b1322] px-2 py-1.5"><div className="text-slate-500">{k}</div><div className="mono text-slate-100" dir="ltr">{v}</div></div>
        ))}
      </div>
      <div dir="ltr">
        <div className="mb-1 text-xs text-slate-400">Probe timeline (tools/icmp_probe.py, measured) — events: {d.events.map((e) => `${e.event}@${e.t}s`).join(' · ')}</div>
        <ResponsiveContainer width="100%" height={220}>
          <ComposedChart data={chart} margin={{ top: 6, right: 10, bottom: 4, left: -8 }}>
            <CartesianGrid stroke="#16213a" vertical={false} />
            <XAxis dataKey="t" type="number" domain={['dataMin', 'dataMax']} tick={{ fill: '#64748b', fontSize: 10 }} stroke="#1e2a44" unit="s" />
            <YAxis tick={{ fill: '#64748b', fontSize: 10 }} stroke="#1e2a44" width={44} />
            <Tooltip contentStyle={{ background: '#0d1626', border: '1px solid #26355a', fontSize: 12 }} labelFormatter={(v) => `t = ${v} s`} />
            <Line name="RTT (ms)" dataKey="rtt" stroke={MODE_COLOR[f.mode]} dot={false} strokeWidth={2} isAnimationActive={false} connectNulls={false} />
            <Scatter name="lost probe" dataKey="lost" fill="#ef4444" shape="cross" isAnimationActive={false} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      {d.captures.length > 0 && <p className="mt-2 text-xs text-slate-400">Captures: <span className="mono">{d.captures.join(', ')}</span></p>}
      {d.capture_analysis && <details className="mt-2"><summary className="cursor-pointer text-xs text-slate-400">Packet capture analysis</summary><Md text={d.capture_analysis} /></details>}
    </Panel>
  );
}

function QaView({ qa }: { qa: any }) {
  const { t } = useT();
  const tests = qa.tests;
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <Panel title={`${t('qa')} — PASS ${qa.qa.pass} / FAIL ${qa.qa.fail}`} icon={<ClipboardCheck size={16} className="text-green-400" />}
        right={<span className="text-xs text-slate-500">results/qa-checklist.md · {qa.qa.generated}</span>}>
        <Rows rows={qa.qa.rows.map((r: any) => [r.result, r.requirement, r.evidence])} />
      </Panel>
      <div className="space-y-4">
        {tests && (
          <Panel title={`${t('tests')} — ${tests.pass}/${tests.total} PASS`} right={<span className="text-xs text-slate-500">run {tests.run}</span>}>
            <Rows rows={tests.tests.map((r: any) => [r.status, `${r.id} ${r.test}`, r.detail])} />
          </Panel>
        )}
        {qa.stale_lock_regression && (
          <Panel title="Stale-lock regression (scripts/test-stale-lock.sh)">
            <p className="text-sm text-slate-300">Status <b>{qa.stale_lock_regression.status}</b> · PASS {qa.stale_lock_regression.pass} · FAIL {qa.stale_lock_regression.fail} · scenarios {qa.stale_lock_regression.scenarios_completed?.join(', ')}</p>
          </Panel>
        )}
      </div>
    </div>
  );
}

function Rows({ rows }: { rows: [string, string, string][] }) {
  return (
    <ul className="scroll-thin max-h-[560px] space-y-1 overflow-auto pe-1" dir="ltr">
      {rows.map(([st, a, b], i) => (
        <li key={i} className="flex gap-2 rounded-md border border-[#18233b] bg-[#0a111e] px-2 py-1.5 text-xs">
          <span className={`h-fit rounded px-1.5 text-[10px] font-bold ${st === 'PASS' ? 'bg-green-500/15 text-green-300' : 'bg-red-500/15 text-red-300'}`}>{st}</span>
          <div className="min-w-0"><div className="text-slate-200">{a}</div><div className="mono break-all text-[10px] text-slate-500">{b}</div></div>
        </li>
      ))}
    </ul>
  );
}

function CapturesView({ caps }: { caps: any[] }) {
  const [open, setOpen] = useState<string | null>(caps.at(-1)?.name ?? null);
  return (
    <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
      <Panel title="captures/*analysis.md">
        <ul className="space-y-1">
          {caps.map((c) => (
            <li key={c.name}>
              <button onClick={() => setOpen(c.name)} className={`w-full rounded-md border px-2 py-1.5 text-left text-xs ${open === c.name ? 'border-cyan-500/50 bg-cyan-500/10' : 'border-[#1e2a44]'}`} dir="ltr">
                <div className="mono text-slate-200">{c.name}</div>
                <div className="text-slate-500">{c.files.length} pcap · {c.total_packets} packets · {Object.entries(c.types).map(([k, v]) => `${k}: ${v}`).join(', ')}</div>
              </button>
            </li>
          ))}
        </ul>
      </Panel>
      <Panel title={open ?? ''}>{open && <Md text={caps.find((c) => c.name === open)?.markdown ?? ''} />}</Panel>
    </div>
  );
}

/** Minimal, safe markdown renderer (text only - no HTML injection). */
function Md({ text }: { text: string }) {
  const out: ReactNode[] = [];
  const lines = text.split('\n');
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i];
    if (l.startsWith('```')) {
      const buf: string[] = [];
      for (i++; i < lines.length && !lines[i].startsWith('```'); i++) buf.push(lines[i]);
      out.push(<pre key={i} className="mono my-2 overflow-auto rounded bg-black/40 p-2 text-[11px] text-slate-300" dir="ltr">{buf.join('\n')}</pre>);
    } else if (l.startsWith('#')) {
      out.push(<div key={i} className="mt-3 font-semibold text-cyan-200">{l.replace(/^#+\s*/, '').replaceAll('`', '')}</div>);
    } else if (l.startsWith('|')) {
      if (/^\|[-| ]+\|$/.test(l)) continue;
      out.push(<div key={i} className="mono grid grid-flow-col gap-2 border-b border-[#16213a] py-0.5 text-[11px] text-slate-300" dir="ltr">
        {l.split('|').slice(1, -1).map((c, j) => <span key={j}>{c.trim().replaceAll('**', '')}</span>)}</div>);
    } else if (l.trim()) {
      out.push(<p key={i} className="my-1 text-xs text-slate-300">{l.replaceAll('**', '').replaceAll('`', '')}</p>);
    }
  }
  return <div className="scroll-thin max-h-[600px] overflow-auto">{out}</div>;
}
