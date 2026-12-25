// Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
// Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh

export type LinkStatus = 'up' | 'down' | 'degraded' | 'unknown';
export type Severity = 'info' | 'ok' | 'warn' | 'error';
export type Source = 'observed' | 'operation' | 'experiment' | 'simulated';

export interface LinkEnd { node: string; ifname: string; ip: string; cost?: number | null }
export interface TopoLink { id: string; a: LinkEnd; b: LinkEnd; type: string; subnet: string; ospf: boolean }
export interface TopoIface {
  name: string; ip: string; type: string; description?: string;
  peer: { node: string; ifname: string; ip: string } | null;
  ospf: { area: string; passive: boolean; network_type: string; cost: number | null } | null;
  gateway?: string | null;
}
export interface TopoNode {
  id: string; kind: 'router' | 'host'; label: string; mgmt_ip: string; container: string;
  interfaces: TopoIface[]; loopback?: string; router_id?: string; gateway?: string | null;
}
export interface Topology {
  source: string; nodes: TopoNode[]; links: TopoLink[];
  ospf: { area: string; hello: number; dead: number };
  paths: { primary: string[]; backup: string[]; test_link: string; note: string };
  costs_source?: string | null; exported?: string;
}

export interface FibPath { nodes: string[]; complete: boolean; reason?: string; hops: { node: string; text: string }[] }
export interface Adjacency { router: string; peer: string; peer_router_id: string; ifname: string; state: string }
export interface Traceroute { ok: boolean; ts: number; src: string; dst: string; nodes: string[];
  hops: { ttl: number; ip: string | null; node: string | null; rtt_ms: number | null }[]; raw: string; error?: string | null }

export interface LiveState {
  ts: number | null; ok: boolean; observed?: number;
  lab: { status: 'RUNNING' | 'DEGRADED' | 'STOPPED' | 'BLOCKED' | 'UNKNOWN'; running?: number; total?: number; error?: string };
  nodes?: Record<string, { container: string; running: boolean }>;
  links?: Record<string, { status: LinkStatus; reasons: string[]; ospf: string[] }>;
  adjacencies?: Adjacency[];
  ospf?: { full: number; expected: number; per_router: Record<string, number> };
  path?: { forward: FibPath; reverse: FibPath } | null;
  poll_ms?: number; last_success?: number | null; last_error?: string | null;
  traceroute?: Traceroute | null; paused?: string | null;
}

export interface NetEvent {
  id: number | string; ts: number; kind: string; message: string; node?: string | null;
  severity: Severity; data?: Record<string, unknown>; source: Source;
}

export interface PingSample { seq: number; t: number; ok: boolean; rtt: number | null }
export interface Outage { start: number; end: number | null; lost: number; duration_ms: number | null; open: boolean }
export interface PingStats {
  running: boolean; started: number | null; interval_ms: number; dst: string | null; sent: number; received: number;
  lost: number; loss_pct: number; rtt_avg_ms: number | null; rtt_min_ms: number | null; rtt_max_ms: number | null;
  rtt_last_ms: number | null; outages: Outage[]; in_outage_since: number | null; error?: string | null; resolution_ms: number;
}

export interface Measurement {
  mode: string; timestamps: Record<string, number | null>;
  ospf_detection_ms: number | null; routing_convergence_ms: number | null; forwarding_recovery_ms: number | null;
  connectivity_outage: Partial<Outage> | null; adjacency_restore_ms: number | null; route_return_ms: number | null;
  monitor_resolution_ms: number | null; ping_running?: boolean; note?: string;
}

export interface OpInfo { name: string; started: number; client?: string; params?: unknown }
export interface OpResult { name: string; ok: boolean; message: string; finished: number; started: number | null; data?: unknown }
export interface OpsStatus {
  current: OpInfo | null; last: OpResult | null; link_state: { cut?: boolean; mode?: string; since?: number };
  measurement: Measurement | null; experiment_result: RunDetail | null; ping: PingStats; lifecycle_lock_free: boolean | null;
}

export interface RunFlat {
  run: string; mode: 'link' | 'silent'; packets_sent: number; packets_lost: number; loss_percent: number;
  probe_interval_ms: number; outage_ms: number; ospf_detection_ms: number | null; route_switch_ms: number | null;
  fib_failover_ms: number | null; adjacency_restore_ms: number | null; route_restore_ms: number | null;
  fib_restore_ms: number | null; normal_nexthop: string; failover_nexthop: string; before_avg_rtt_ms: number;
  during_avg_rtt_ms: number; after_avg_rtt_ms: number; duration_s: number; latest?: boolean;
}
export interface RunPhase { traceroute_pc1_pc2: string | null; path_nodes: string[]; traceroute_pc2_pc1: string | null;
  r2_fib_pc2lan: string; ospf_neighbors: Record<string, string | null>; routes: Record<string, string | null> }
export interface RunDetail {
  run: string; summary: Record<string, unknown>; flat: RunFlat; phases: Record<'before' | 'during' | 'after', RunPhase>;
  probe_timeline: { t: number; ok: boolean; rtt: number | null }[]; events: { t: number; event: string }[];
  summary_md: string | null; captures: string[]; capture_analysis: string | null;
}

export interface Project {
  student_name: string; major: string; university: string; supervisor: string;
  project_title: string; project_subtitle?: string;
}

/** What the topology view renders - derived from either live data or the simulation. */
export interface ViewModel {
  source: 'live' | 'simulated';
  links: Record<string, { status: LinkStatus; reasons: string[]; ospf: string[] }>;
  nodes: Record<string, { running: boolean | null }>;
  activePath: string[] | null;
  pathComplete: boolean;
  pathSource: string;
  traffic: 'flowing' | 'dropping' | 'idle';
  stale: boolean;
}
