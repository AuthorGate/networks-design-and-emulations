// Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
// Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
import { motion } from 'framer-motion';
import { Cable, Monitor, RefreshCw, Route, Router, X } from 'lucide-react';
import { Fragment, useCallback, useEffect, useState, type ReactNode } from 'react';
import { api } from '../api';
import { useT } from '../i18n';
import type { Session } from '../session';
import type { Traceroute } from '../types';
import type { Selection } from './topology/TopologyView';
import { STATUS_COLOR } from './topology/elements';
import { Button, SourceBadge, fmtTime } from './ui';

/* eslint-disable @typescript-eslint/no-explicit-any */
export default function Inspector({ s, sel, onClose }: { s: Session; sel: NonNullable<Selection>; onClose: () => void }) {
  const { t } = useT();
  return (
    <motion.aside initial={{ x: 40, opacity: 0 }} animate={{ x: 0, opacity: 1 }} exit={{ x: 40, opacity: 0 }}
      className="panel scroll-thin fixed inset-y-3 end-3 z-50 w-[min(560px,94vw)] overflow-y-auto p-4 shadow-2xl" role="complementary">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="flex items-center gap-2 font-semibold text-slate-100">
          {sel.kind === 'link' ? <Cable size={18} className="text-cyan-400" /> : <Router size={18} className="text-cyan-400" />}
          {sel.kind === 'link' ? t('linkInspector') : t('inspector')} — <span className="text-cyan-300">{sel.id.toUpperCase()}</span>
        </h2>
        <button onClick={onClose} aria-label={t('close')} className="rounded-md p-1 text-slate-400 hover:bg-white/5 hover:text-white"><X size={18} /></button>
      </div>
      {sel.kind === 'link' ? <LinkDetails s={s} id={sel.id} /> : <NodeDetails s={s} id={sel.id} />}
    </motion.aside>
  );
}

function Section({ title, children, right }: { title: string; children: ReactNode; right?: ReactNode }) {
  return (
    <div className="mb-4">
      <div className="mb-1.5 flex items-center justify-between"><h3 className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">{title}</h3>{right}</div>
      {children}
    </div>
  );
}

function KV({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 text-sm">
      {rows.map(([k, v]) => <Fragment key={k}><dt className="text-slate-400">{k}</dt><dd className="mono text-slate-100" dir="ltr">{v ?? '—'}</dd></Fragment>)}
    </dl>
  );
}

function Table({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-[#1e2a44]" dir="ltr">
      <table className="w-full text-left text-xs">
        <thead className="bg-[#0b1322] text-slate-400"><tr>{head.map((h) => <th key={h} className="px-2 py-1.5 font-medium">{h}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i} className="border-t border-[#16213a]">{r.map((c, j) => <td key={j} className="mono px-2 py-1 text-slate-200">{c}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

const pill = (ok: boolean | null, text: string) => (
  <span className={`rounded px-1.5 py-px text-[11px] font-semibold ${ok === true ? 'bg-green-500/15 text-green-300' : ok === false ? 'bg-red-500/15 text-red-300' : 'bg-slate-500/15 text-slate-300'}`}>{text}</span>
);

function NodeDetails({ s, id }: { s: Session; id: string }) {
  const { t } = useT();
  const node = s.topo.nodes.find((n) => n.id === id)!;
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [tr, setTr] = useState<Traceroute | null>(null);
  const [trBusy, setTrBusy] = useState(false);
  const load = useCallback(async () => {
    if (s.simulated) return;
    setLoading(true); setErr(null);
    try { setData(await api(`/api/devices/${id}`)); } catch (e) { setErr((e as Error).message); } finally { setLoading(false); }
  }, [id, s.simulated]);
  useEffect(() => { setData(null); setTr(null); void load(); }, [load]);

  const runTr = async () => {
    setTrBusy(true);
    try { setTr(await api<Traceroute>(`/api/devices/${id}/traceroute`, { method: 'POST', body: {} })); }
    catch (e) { setErr((e as Error).message); } finally { setTrBusy(false); }
  };

  const running = s.view.nodes[id]?.running ?? null;
  const header = (
    <div className="mb-4 flex items-center gap-3 rounded-xl border border-[#1e2a44] bg-[#0b1322] p-3">
      {node.kind === 'router' ? <Router size={30} className="text-sky-300" /> : <Monitor size={30} className="text-sky-300" />}
      <div className="flex-1">
        <div className="text-lg font-bold text-white">{node.label} <span className="text-xs font-normal text-slate-400">{node.container}</span></div>
        <div className="text-xs text-slate-400">{node.kind === 'router' ? 'FRRouting 10.7.1 · OSPF area 0' : 'Linux host (python:alpine)'}</div>
      </div>
      <div className="flex flex-col items-end gap-1">
        <SourceBadge simulated={s.simulated} />
        {pill(s.stale ? null : running, s.stale ? t('unknown') : running ? t('running') : running === false ? t('stopped') : t('unknown'))}
      </div>
    </div>
  );

  if (s.simulated || !data) {
    return (
      <div>
        {header}
        {err && <p className="mb-3 rounded-md bg-red-500/10 p-2 text-sm text-red-300">{err}</p>}
        {loading && <p className="mb-3 text-sm text-slate-400">{t('loading')}</p>}
        <p className="mb-3 text-xs text-amber-300/80">{s.simulated ? t('notLive') : ''} {t('fromModel')} ({s.topo.source})</p>
        <Section title={t('interfaces')}>
          <Table head={['if', 'IPv4', 'peer', 'OSPF']} rows={node.interfaces.map((i) => [i.name, i.ip, i.peer ? `${i.peer.node} ${i.peer.ifname}` : '—',
            i.ospf ? `${i.ospf.passive ? 'passive' : i.ospf.network_type}${i.ospf.cost != null ? ` · cost ${i.ospf.cost}` : ''}` : '—'])} />
        </Section>
        <KV rows={[[t('mgmtIp'), node.mgmt_ip], ...(node.kind === 'router' ? [[t('routerId'), node.router_id], ['Loopback', node.loopback]] as [string, ReactNode][] : [[t('gateway'), node.gateway]] as [string, ReactNode][])]} />
      </div>
    );
  }

  if (!data.reachable) return <div>{header}<p className="rounded-md bg-red-500/10 p-3 text-sm text-red-300">{data.error}</p></div>;

  return (
    <div>
      {header}
      <div className="mb-3 flex items-center justify-between text-xs text-slate-500">
        <span>Read live at {fmtTime(data.ts)}</span>
        <Button onClick={load} busy={loading} icon={<RefreshCw size={14} />}>{t('refresh')}</Button>
      </div>
      {data.kind === 'router' ? (
        <>
          <Section title={t('status')}>
            <KV rows={[[t('status'), data.status], [t('mgmtIp'), data.mgmt_ip], [t('routerId'), data.router_id], ['Loopback', data.loopback],
              ['SPF last run', data.ospf?.spf_last_executed_ms_ago != null ? `${(data.ospf.spf_last_executed_ms_ago / 1000).toFixed(1)} s ago (${data.ospf.spf_last_ms ?? '?'} ms)` : '—']]} />
          </Section>
          <Section title={t('interfaces')}>
            <Table head={['if', 'IPv4', 'admin', 'oper', 'role']} rows={data.interfaces.map((i: any) => [i.name, i.addrs.join(', '),
              pill(i.admin === 'UP', i.admin), pill(i.oper === 'UP' || i.oper === 'UNKNOWN', i.oper), <span className="text-slate-400">{i.role}</span>])} />
          </Section>
          <Section title={t('neighbors')}>
            <Table head={['router-id', 'node', 'state', 'address', 'iface', 'up', 'dead']} rows={data.neighbors.map((n: any) => [n.router_id, n.node?.toUpperCase(),
              pill(n.state?.startsWith('Full'), n.state), n.address, n.iface, n.uptime, n.dead_time])} />
            {data.neighbors.length === 0 && <p className="text-xs text-red-300">No OSPF neighbours.</p>}
          </Section>
          <Section title={t('routes')}>
            <Table head={['prefix', 'proto', 'AD/metric', 'next hop']} rows={data.routes.map((r: any) => [r.prefix,
              <span className={r.protocol === 'ospf' ? 'text-cyan-300' : 'text-slate-300'}>{r.protocol}</span>, `${r.distance}/${r.metric}`,
              r.nexthops.map((h: any) => (h.connected ? `connected ${h.iface}` : `via ${h.ip} ${h.iface}`)).join(', ')])} />
          </Section>
          <Section title={t('runningConfig')}>
            <pre className="scroll-thin mono max-h-80 overflow-auto rounded-lg border border-[#1e2a44] bg-black/40 p-2 text-[11px] text-slate-300" dir="ltr">{data.running_config}</pre>
          </Section>
        </>
      ) : (
        <>
          <Section title={t('status')}>
            <KV rows={[[t('status'), data.status], [t('ipAddress'), data.lab_ip], [t('gateway'), data.lab_gateway], [t('mgmtIp'), `${data.mgmt_ip} (eth0, not used for lab traffic)`]]} />
          </Section>
          <Section title={t('interfaces')}>
            <Table head={['if', 'IPv4', 'admin', 'oper', 'role']} rows={data.interfaces.map((i: any) => [i.name, i.addrs.join(', '),
              pill(i.admin === 'UP', i.admin), pill(i.oper === 'UP' || i.oper === 'UNKNOWN', i.oper), <span className="text-slate-400">{i.role}</span>])} />
          </Section>
          <Section title={t('routes')}>
            <Table head={['dst', 'gateway', 'dev', 'proto']} rows={data.routes.map((r: any) => [r.dst, r.gateway ?? '—', r.dev, r.protocol ?? '—'])} />
          </Section>
          <Section title={`${t('connectivity')} → ${data.connectivity.target.toUpperCase()} (${data.connectivity.target_ip})`}>
            <div className="flex flex-wrap items-center gap-3 text-sm">
              {pill(data.connectivity.ok, data.connectivity.ok ? 'REACHABLE' : 'UNREACHABLE')}
              <span className="mono text-slate-300">{data.connectivity.received}/{data.connectivity.sent} replies · {data.connectivity.loss_pct}% loss · avg {data.connectivity.rtt_avg_ms ?? '—'} ms</span>
            </div>
          </Section>
          <Section title="Traceroute" right={<Button onClick={runTr} busy={trBusy} icon={<Route size={14} />}>{t('runTraceroute')}</Button>}>
            {tr ? (
              <>
                <div className="mono mb-1 text-sm text-cyan-300">{tr.nodes.map((n) => n.toUpperCase()).join(' → ')} {pill(tr.ok, tr.ok ? 'OK' : 'INCOMPLETE')}</div>
                <pre className="mono overflow-auto rounded-lg border border-[#1e2a44] bg-black/40 p-2 text-[11px] text-slate-300" dir="ltr">{tr.raw}</pre>
              </>
            ) : <p className="text-xs text-slate-500">—</p>}
          </Section>
        </>
      )}
    </div>
  );
}

function LinkDetails({ s, id }: { s: Session; id: string }) {
  const { t } = useT();
  const l = s.topo.links.find((x) => x.id === id)!;
  const st = s.stale ? undefined : s.view.links[id];
  const status = st?.status ?? 'unknown';
  const onPath = (s.view.activePath ?? []).join('-');
  const used = s.view.activePath ? s.view.activePath.some((n, i, a) => i + 1 < a.length && [n, a[i + 1]].sort().join('-') === id) : false;
  return (
    <div>
      <div className="mb-4 flex items-center justify-between rounded-xl border border-[#1e2a44] bg-[#0b1322] p-3">
        <div>
          <div className="text-lg font-bold text-white">{l.a.node.toUpperCase()} ↔ {l.b.node.toUpperCase()}</div>
          <div className="mono text-xs text-slate-400">{l.subnet} · {l.type} · {l.ospf ? 'OSPF point-to-point' : 'host LAN (OSPF passive on router side)'}</div>
        </div>
        <div className="flex flex-col items-end gap-1">
          <SourceBadge simulated={s.simulated} />
          <span className="rounded px-2 py-0.5 text-xs font-bold uppercase" style={{ color: STATUS_COLOR[status], background: `${STATUS_COLOR[status]}22` }}>{status}</span>
        </div>
      </div>
      <Table head={['end', 'interface', 'IPv4', 'OSPF cost']} rows={[l.a, l.b].map((e) => [e.node.toUpperCase(), e.ifname, e.ip, e.cost ?? '—'])} />
      <div className="mt-4 space-y-2 text-sm">
        <KV rows={[[t('status'), status], ['OSPF', st?.ospf?.length ? st.ospf.join(' / ') : '—'],
          [t('currentPath'), used ? `on path (${onPath.toUpperCase().replaceAll('-', ' → ')})` : 'not used by PC1 → PC2'],
          ['Evidence', st?.reasons?.length ? st.reasons.join('; ') : status === 'up' ? 'interfaces UP, no netem, adjacency FULL' : '—']]} />
      </div>
    </div>
  );
}
