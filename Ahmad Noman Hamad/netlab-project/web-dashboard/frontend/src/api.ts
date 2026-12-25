// Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
// Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
import { useCallback, useEffect, useRef, useState } from 'react';
import type { LiveState, Measurement, NetEvent, OpsStatus, PingSample, PingStats, Project, Topology, Traceroute } from './types';

const TOKEN_KEY = 'shiva-dashboard-token';

export const tokenStore = {
  get: (): string | null => sessionStorage.getItem(TOKEN_KEY) ?? localStorage.getItem(TOKEN_KEY),
  set: (t: string, remember: boolean) => {
    sessionStorage.setItem(TOKEN_KEY, t);
    if (remember) localStorage.setItem(TOKEN_KEY, t); else localStorage.removeItem(TOKEN_KEY);
  },
  clear: () => { sessionStorage.removeItem(TOKEN_KEY); localStorage.removeItem(TOKEN_KEY); },
};

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function api<T = unknown>(path: string, opts: { method?: string; body?: unknown; token?: string | null; timeoutMs?: number } = {}): Promise<T> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), opts.timeoutMs ?? 60000);
  try {
    const res = await fetch(path, {
      method: opts.method ?? (opts.body !== undefined ? 'POST' : 'GET'),
      headers: {
        ...(opts.body !== undefined ? { 'Content-Type': 'application/json' } : {}),
        ...((opts.token ?? tokenStore.get()) ? { Authorization: `Bearer ${opts.token ?? tokenStore.get()}` } : {}),
      },
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
      signal: ctrl.signal,
    });
    const text = await res.text();
    let data: unknown = null;
    try { data = text ? JSON.parse(text) : null; } catch { data = text; }
    if (!res.ok) {
      const d = data as { detail?: unknown };
      const msg = typeof d?.detail === 'string' ? d.detail : Array.isArray(d?.detail) ? 'rejected by input validation' : `HTTP ${res.status}`;
      throw new ApiError(res.status, msg);
    }
    return data as T;
  } catch (e) {
    if (e instanceof ApiError) throw e;
    throw new ApiError(0, (e as Error).name === 'AbortError' ? 'request timed out' : 'backend unreachable');
  } finally {
    clearTimeout(timer);
  }
}

/** Authenticated download (bearer header, so a plain link cannot be used). */
export async function download(path: string, filename: string): Promise<void> {
  const res = await fetch(path, { headers: { Authorization: `Bearer ${tokenStore.get() ?? ''}` } });
  if (!res.ok) throw new ApiError(res.status, `download failed (HTTP ${res.status})`);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = filename; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

export type ConnStatus = 'idle' | 'connecting' | 'connected' | 'disconnected' | 'auth_failed';

export interface OpLogLine { ts: number; op: string; line: string }

export interface LiveStore {
  conn: ConnStatus;
  lastMessage: number | null;
  topology: Topology | null;
  state: LiveState | null;
  ops: OpsStatus | null;
  events: NetEvent[];
  oplog: OpLogLine[];
  samples: PingSample[];
  ping: PingStats | null;
  measurement: Measurement | null;
  project: Project | null;
  traceroute: Traceroute | null;
}

const empty: LiveStore = { conn: 'idle', lastMessage: null, topology: null, state: null, ops: null, events: [], oplog: [],
  samples: [], ping: null, measurement: null, project: null, traceroute: null };

/** WebSocket connection to the backend with token auth, reconnection and bounded buffers. */
export function useLive(token: string | null, enabled: boolean): LiveStore & { reconnect: () => void } {
  const [store, setStore] = useState<LiveStore>(empty);
  const wsRef = useRef<WebSocket | null>(null);
  const retry = useRef(0);
  const timer = useRef<number | null>(null);
  const alive = useRef(true);
  const [nonce, setNonce] = useState(0);

  const reconnect = useCallback(() => { retry.current = 0; setNonce((n) => n + 1); }, []);

  useEffect(() => {
    alive.current = true;
    if (!enabled || !token) { setStore((s) => ({ ...s, conn: 'idle' })); return; }
    let pingTimer: number | null = null;
    const connect = () => {
      if (!alive.current) return;
      setStore((s) => ({ ...s, conn: 'connecting' }));
      const proto = location.protocol === 'https:' ? 'wss' : 'ws';
      const ws = new WebSocket(`${proto}://${location.host}/ws`);
      wsRef.current = ws;
      ws.onopen = () => {
        ws.send(JSON.stringify({ type: 'auth', token }));
        pingTimer = window.setInterval(() => ws.readyState === 1 && ws.send('ping'), 15000);
      };
      ws.onmessage = (ev) => {
        let m: Record<string, unknown>;
        try { m = JSON.parse(ev.data); } catch { return; }
        const now = Date.now() / 1000;
        setStore((s) => reduce(s, m, now));
        if (m.type === 'hello') retry.current = 0;
      };
      ws.onclose = (ev) => {
        if (pingTimer) window.clearInterval(pingTimer);
        if (!alive.current) return;
        const authFailed = ev.code === 1008;
        setStore((s) => ({ ...s, conn: authFailed && s.conn !== 'connected' ? 'auth_failed' : 'disconnected' }));
        if (authFailed && retry.current > 2) return;
        const delay = Math.min(15000, 1000 * 2 ** retry.current++);
        timer.current = window.setTimeout(connect, delay);
      };
      ws.onerror = () => ws.close();
    };
    connect();
    return () => {
      alive.current = false;
      if (timer.current) window.clearTimeout(timer.current);
      if (pingTimer) window.clearInterval(pingTimer);
      wsRef.current?.close();
    };
  }, [token, enabled, nonce]);

  return { ...store, reconnect };
}

function reduce(s: LiveStore, m: Record<string, unknown>, now: number): LiveStore {
  switch (m.type) {
    case 'hello': {
      const ops = m.ops as OpsStatus;
      return { ...s, conn: 'connected', lastMessage: now, topology: m.topology as Topology, state: m.state as LiveState,
        ops, events: (m.events as NetEvent[]) ?? [], oplog: (m.oplog as OpLogLine[]) ?? [],
        samples: (m.ping_samples as PingSample[]) ?? [], ping: ops?.ping ?? null, measurement: ops?.measurement ?? null,
        project: m.project as Project, traceroute: (m.state as LiveState)?.traceroute ?? null };
    }
    case 'state': {
      const st = m.state as LiveState;
      return { ...s, lastMessage: now, state: st, traceroute: st.traceroute ?? s.traceroute };
    }
    case 'topology': return { ...s, lastMessage: now, topology: m.topology as Topology };
    case 'event': return { ...s, lastMessage: now, events: [...s.events, m.event as NetEvent].slice(-600) };
    case 'oplog': return { ...s, lastMessage: now, oplog: [...s.oplog, m as unknown as OpLogLine].slice(-800) };
    case 'ping': return { ...s, lastMessage: now, samples: [...s.samples, ...(m.samples as PingSample[])].slice(-1500), ping: m.stats as PingStats };
    case 'ping_stats': return { ...s, lastMessage: now, ping: m.stats as PingStats };
    case 'ops': {
      const ops = m.ops as OpsStatus;
      return { ...s, lastMessage: now, ops, ping: ops.ping, measurement: ops.measurement ?? s.measurement };
    }
    case 'measurement': return { ...s, lastMessage: now, measurement: m.measurement as Measurement };
    case 'traceroute': return { ...s, lastMessage: now, traceroute: m.traceroute as Traceroute };
    case 'pong': return { ...s, lastMessage: now };
    case 'auth_failed': return { ...s, conn: 'auth_failed' };
    default: return s;
  }
}
