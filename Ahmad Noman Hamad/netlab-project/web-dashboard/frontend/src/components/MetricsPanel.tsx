// Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
// Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
import { Gauge, ListOrdered } from 'lucide-react';
import { useMemo } from 'react';
import { CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Scatter, Tooltip, XAxis, YAxis } from 'recharts';
import { useT } from '../i18n';
import type { Session } from '../session';
import { EventRow } from './ExplanationPanel';
import { Panel, SourceBadge, Tile, fmtMs } from './ui';

const RTT_COLOR = '#0891b2';      // validated categorical slot 1 (dark surface)
const LOSS_COLOR = '#ef4444';     // reserved status colour (critical), always with a text label

export function useTiles(s: Session) {
  const st = s.liveState;
  const m = s.measurement;
  const p = s.ping;
  const lastOutage = p?.outages?.length ? p.outages[p.outages.length - 1] : null;
  const outageMs = m?.connectivity_outage?.duration_ms ?? lastOutage?.duration_ms ?? null;
  let devices = '—', adj = '—';
  if (s.simulated) {
    const a = s.view.links[s.topo.paths.test_link]?.ospf?.[0] === 'Full' ? 6 : 4;
    devices = '5/5'; adj = `${a}/6`;
  } else if (!s.stale && st) {
    devices = `${st.lab.running ?? 0}/${st.lab.total ?? 5}`;
    adj = st.ospf ? `${st.ospf.full}/${st.ospf.expected}` : '—';
  }
  const op = s.ops?.current ? Date.now() / 1000 - s.ops.current.started
    : s.ops?.last?.started ? s.ops.last.finished - s.ops.last.started : null;
  return { devices, adj, outageMs, op, m, p };
}

export default function MetricsPanel({ s, big = false }: { s: Session; big?: boolean }) {
  const { t } = useT();
  const { devices, adj, outageMs, op, m, p } = useTiles(s);
  const sim = s.simulated;
  const devTone = devices === '5/5' ? 'green' : devices === '—' ? 'slate' : 'red';
  const adjTone = adj === '6/6' ? 'green' : adj === '—' ? 'slate' : 'amber';
  return (
    <Panel title={t('metrics')} icon={<Gauge size={16} className="text-cyan-400" />} right={<SourceBadge simulated={sim} />}>
      <div className={`grid gap-2 ${big ? 'grid-cols-2' : 'grid-cols-2 sm:grid-cols-3 xl:grid-cols-4'}`}>
        <Tile simulated={sim} big={big} label={t('runningDevices')} value={devices} tone={devTone} />
        <Tile simulated={sim} big={big} label={t('adjacencies')} value={adj} tone={adjTone} />
        <Tile simulated={sim} big={big} label={t('sent')} value={p?.sent ?? 0} sub={p?.running ? `PC1 → PC2 · ${p.interval_ms} ms` : undefined} />
        <Tile simulated={sim} big={big} label={t('received')} value={p?.received ?? 0} tone="green" />
        <Tile simulated={sim} big={big} label={t('lost')} value={p?.lost ?? 0} tone={(p?.lost ?? 0) > 0 ? 'red' : 'slate'} />
        <Tile simulated={sim} big={big} label={t('lossPct')} value={(p?.loss_pct ?? 0).toFixed(2)} unit="%" tone={(p?.loss_pct ?? 0) > 0 ? 'red' : 'slate'} />
        <Tile simulated={sim} big={big} label={t('rtt')} value={p?.rtt_avg_ms != null ? p.rtt_avg_ms.toFixed(3) : '—'} unit="ms avg"
          sub={p?.rtt_last_ms != null ? `last ${p.rtt_last_ms.toFixed(3)} · max ${p.rtt_max_ms?.toFixed(3)}` : undefined} tone="cyan" />
        <Tile simulated={sim} big={big} label={t('outage')} value={fmtMs(outageMs)} tone={outageMs ? 'red' : 'slate'}
          sub={p?.in_outage_since ? 'OUTAGE IN PROGRESS' : outageMs ? `±${p?.resolution_ms ?? '?'} ms (probe interval)` : t('notMeasured')} />
        {!big && <>
          <Tile simulated={sim} label={t('detection')} value={fmtMs(m?.ospf_detection_ms)} tone="amber" sub="cut → OSPF neighbour lost" />
          <Tile simulated={sim} label={t('convergence')} value={fmtMs(m?.routing_convergence_ms)} tone="amber" sub="cut → R2 FIB on alternate path" />
          <Tile simulated={sim} label={t('fwdRecovery')} value={fmtMs(m?.forwarding_recovery_ms)} tone="green" sub="cut → first probe delivered again" />
          <Tile simulated={sim} label={t('adjRestore')} value={fmtMs(m?.adjacency_restore_ms)} tone="green" sub="restore → OSPF FULL" />
          <Tile simulated={sim} label={t('routeReturn')} value={fmtMs(m?.route_return_ms)} tone="green" sub="restore → R2 FIB direct again" />
          <Tile simulated={sim} label={t('expDuration')} value={op != null ? `${op.toFixed(1)} s` : '—'} sub={s.ops?.current?.name ?? s.ops?.last?.name ?? (sim ? s.scenario ?? '' : '')} />
        </>}
      </div>
      {!sim && m?.monitor_resolution_ms && !big && (
        <p className="mt-2 text-[11px] text-slate-500">Control-plane timings polled inside R2 every ~{m.monitor_resolution_ms} ms; outage resolution = probe interval. {!p?.running && !outageMs ? t('needPing') : ''}</p>
      )}
      {sim && !big && <p className="mt-2 text-[11px] text-amber-300/80">{t('simBanner')}</p>}
      <RttChart s={s} height={big ? 200 : 220} />
    </Panel>
  );
}

export function RttChart({ s, height = 220 }: { s: Session; height?: number }) {
  const { t } = useT();
  const data = useMemo(() => {
    const xs = s.samples.slice(-600);
    if (!xs.length) return [];
    const t0 = xs[0].t;
    return xs.map((x) => ({ t: +(x.t - t0).toFixed(2), rtt: x.ok ? x.rtt : null, lost: x.ok ? null : 0 }));
  }, [s.samples]);
  return (
    <div className="mt-3" dir="ltr">
      <div className="mb-1 flex items-center justify-between text-xs text-slate-400">
        <span>{t('rttChart')}</span><SourceBadge simulated={s.simulated} />
      </div>
      {data.length === 0 ? (
        <div className="flex items-center justify-center rounded-lg border border-dashed border-[#1e2a44] text-xs text-slate-500" style={{ height }}>
          {t('startPing')} →
        </div>
      ) : (
        <ResponsiveContainer width="100%" height={height}>
          <ComposedChart data={data} margin={{ top: 6, right: 10, bottom: 4, left: -8 }}>
            <CartesianGrid stroke="#16213a" vertical={false} />
            <XAxis dataKey="t" type="number" domain={['dataMin', 'dataMax']} tick={{ fill: '#64748b', fontSize: 10 }} stroke="#1e2a44" unit="s" />
            <YAxis tick={{ fill: '#64748b', fontSize: 10 }} stroke="#1e2a44" width={44} domain={[0, 'auto']} />
            <Tooltip contentStyle={{ background: '#0d1626', border: '1px solid #26355a', fontSize: 12 }} labelStyle={{ color: '#94a3b8' }}
              labelFormatter={(v) => `t = ${v} s`} formatter={(v: number, n: string) => (n === t('lostProbe') ? ['LOST', n] : [`${v} ms`, n])} />
            <Legend wrapperStyle={{ fontSize: 11 }} />
            <Line name="RTT" dataKey="rtt" stroke={RTT_COLOR} strokeWidth={2} dot={false} isAnimationActive={false} connectNulls={false} />
            <Scatter name={t('lostProbe')} dataKey="lost" fill={LOSS_COLOR} shape="cross" isAnimationActive={false} />
          </ComposedChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}

export function EventTimeline({ s }: { s: Session }) {
  const { t } = useT();
  const evs = s.events.slice(-80).reverse();
  return (
    <Panel title={t('timeline')} icon={<ListOrdered size={16} className="text-cyan-400" />} right={<SourceBadge simulated={s.simulated} />}>
      <ul className="scroll-thin max-h-80 space-y-1 overflow-auto pe-1" dir="ltr">
        {evs.length === 0 && <li className="text-sm text-slate-500">{t('noEvents')}</li>}
        {evs.map((e) => <EventRow key={e.id} e={e} />)}
      </ul>
    </Panel>
  );
}
