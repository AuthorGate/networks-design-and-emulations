// Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
// Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
import { useEffect, useMemo, useState } from 'react';
import { api, type ConnStatus, type LiveStore, type OpLogLine } from './api';
import staticTopo from './data/topology.json';
import type { FailMode } from './sim/engine';
import { useSimulation } from './sim/useSimulation';
import type { LiveState, Measurement, NetEvent, OpsStatus, PingSample, PingStats, Project, Topology, ViewModel } from './types';

export type Mode = 'simulation' | 'live';

/** Official identity, mirrored from project-info.conf (Live Mode reads it from /api/project). */
export const DEFAULT_PROJECT: Project = {
  student_name: 'Ahmad Noman Hamad', major: 'Network and Information Security',
  university: 'An-Najah National University', supervisor: 'Dr. Jehad Hamamreh', project_title: 'Sh!Va Network Automation Lab',
};

export interface Actions {
  startNet: () => Promise<void>; stopNet: () => Promise<void>; restartNet: () => Promise<void>;
  startPing: () => Promise<void>; stopPing: () => Promise<void>;
  cut: (mode: FailMode) => Promise<void>; restore: () => Promise<void>;
  experiment: (mode: FailMode, capture: boolean) => Promise<void>; reset: () => Promise<void>;
}

export interface Session {
  mode: Mode; simulated: boolean; topo: Topology; view: ViewModel; events: NetEvent[]; samples: PingSample[];
  ping: PingStats | null; measurement: Measurement | null; liveState: LiveState | null; ops: OpsStatus | null;
  conn: ConnStatus; lastSuccess: number | null; oplog: OpLogLine[]; project: Project; actions: Actions;
  busy: string | null; linkCut: boolean; scenario: string | null; stale: boolean;
  can: Record<'startNet' | 'stopNet' | 'restartNet' | 'startPing' | 'stopPing' | 'cut' | 'restore' | 'experiment' | 'reset', boolean>;
}

const STALE_AFTER_S = 10;

export function deriveLiveView(live: LiveStore, now: number): ViewModel {
  const st = live.state;
  const stale = live.conn !== 'connected' || !st || !live.lastMessage || now - live.lastMessage > STALE_AFTER_S || !st.ok;
  const fwd = st?.path?.forward;
  const tr = live.traceroute;
  const trAgrees = !!(tr?.ok && fwd && tr.nodes.join() === fwd.nodes.join());
  return {
    source: 'live', stale,
    links: st?.links ?? {},
    nodes: Object.fromEntries(Object.entries(st?.nodes ?? {}).map(([k, v]) => [k, { running: v.running }])),
    activePath: fwd?.nodes ?? null, pathComplete: !!fwd?.complete,
    pathSource: `router FIBs${trAgrees ? ' + traceroute ✓' : ''}`,
    traffic: live.ping?.running ? (live.ping.in_outage_since ? 'dropping' : 'flowing') : 'idle',
  };
}

export function useSession(mode: Mode, live: LiveStore, toast: (tone: 'ok' | 'error' | 'info' | 'warn', text: string) => void): Session {
  const sim = useSimulation(mode === 'simulation');
  const [now, setNow] = useState(Date.now() / 1000);
  useEffect(() => { const id = setInterval(() => setNow(Date.now() / 1000), 1000); return () => clearInterval(id); }, []);
  const topo = (live.topology ?? staticTopo) as Topology;

  const liveActions: Actions = useMemo(() => {
    const call = async (label: string, path: string, body?: unknown) => {
      try {
        const r = await api<{ message?: string; accepted?: boolean }>(path, { method: 'POST', body: body ?? {}, timeoutMs: 90000 });
        toast('ok', r?.message ? `${label}: ${r.message}` : `${label}: ${r?.accepted ? 'started' : 'done'}`);
      } catch (e) {
        toast('error', `${label}: ${(e as Error).message}`);
      }
    };
    return {
      startNet: () => call('Start Network', '/api/lab/start'),
      stopNet: () => call('Stop Network', '/api/lab/stop'),
      restartNet: () => call('Restart Network', '/api/lab/restart'),
      startPing: () => call('Continuous ping', '/api/ping/start', { interval_ms: 100, duration_s: 1800 }),
      stopPing: () => call('Continuous ping', '/api/ping/stop'),
      cut: (m) => call('Cut R2-R3', '/api/link/cut', { mode: m }),
      restore: () => call('Restore R2-R3', '/api/link/restore'),
      experiment: (m, capture) => call(`${m === 'link' ? 'Link' : 'Silent'} failure experiment`, `/api/experiments/${m}`, { capture }),
      reset: () => call('Reset', '/api/reset'),
    };
  }, [toast]);

  const simActions: Actions = useMemo(() => ({
    startNet: async () => undefined, stopNet: async () => undefined, restartNet: async () => undefined,
    startPing: async () => sim.actions.startPing(), stopPing: async () => sim.actions.stopPing(),
    cut: async (m) => sim.actions.cut(m), restore: async () => sim.actions.restore(),
    experiment: async (m) => sim.actions.play(m), reset: async () => sim.actions.reset(),
  }), [sim.actions]);

  if (mode === 'simulation') {
    const e = sim.engine;
    const broken = e.broken;
    return {
      mode, simulated: true, topo, view: e.view(topo), events: e.events.slice(), samples: e.samples.slice(), ping: e.pingStats(),
      measurement: e.measurement(), liveState: null, ops: null, conn: live.conn, lastSuccess: null, oplog: [],
      project: live.project ?? DEFAULT_PROJECT, actions: simActions, busy: e.scenario ? `scenario-${e.scenario}` : null,
      linkCut: broken, scenario: e.scenario, stale: false,
      can: { startNet: false, stopNet: false, restartNet: false, startPing: !e.pingRunning, stopPing: e.pingRunning,
             cut: !broken && !e.scenario, restore: broken && !e.scenario, experiment: !e.scenario, reset: true },
    };
  }
  const view = deriveLiveView(live, now);
  const st = live.state;
  const busy = live.ops?.current?.name ?? null;
  const ok = !view.stale;
  const running = ok && st?.lab.status === 'RUNNING';
  const linkCut = !!live.ops?.link_state?.cut;
  const testLink = st?.links?.[topo.paths.test_link]?.status;
  return {
    mode, simulated: false, topo, view, events: live.events, samples: live.samples, ping: live.ping,
    measurement: live.measurement, liveState: st, ops: live.ops, conn: live.conn, lastSuccess: st?.last_success ?? null,
    oplog: live.oplog, project: live.project ?? DEFAULT_PROJECT, actions: liveActions, busy, linkCut, scenario: null, stale: view.stale,
    can: {
      startNet: ok && !busy, stopNet: ok && !busy && (st?.lab.running ?? 0) > 0, restartNet: ok && !busy,
      startPing: running && !live.ping?.running, stopPing: ok && !!live.ping?.running,
      cut: running && !busy && !linkCut && testLink === 'up',
      restore: running && !busy && (linkCut || (testLink !== undefined && testLink !== 'up')),
      experiment: running && !busy && !linkCut,
      reset: ok && (!busy || busy.startsWith('experiment-')),
    },
  };
}
