// Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
// Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
/**
 * Educational OSPF failover SIMULATION. Runs entirely in the browser, needs no
 * backend and never claims to be a measurement: every event has source
 * 'simulated' and every number is labelled SIMULATED in the UI.
 *
 * Timing model is derived from the project's REAL configuration (topology.yml:
 * hello 1 s / dead 4 s; running config: SPF throttle 10/50/500 ms) so the
 * behaviour is realistic, but the values are generated, not observed.
 */
import type { LinkStatus, Measurement, NetEvent, PingSample, PingStats, Severity, Topology, ViewModel } from '../types';

export type FailMode = 'link' | 'silent';
type Adj = 'Full' | 'Down' | 'Init' | '2-Way' | 'ExStart' | 'Exchange' | 'Loading';

interface Timer { at: number; fn: () => void }

export interface SimSnapshot {
  ifaceDown: boolean; netem: boolean; adj: Adj; fib: 'direct' | 'alternate'; scenario: string | null;
  events: NetEvent[]; samples: PingSample[]; ping: PingStats; measurement: Measurement | null; version: number;
}

export const SIM_TIMING = {
  helloMs: 1000, deadMs: 4000, spfInitialMs: 10, linkDetectMs: [35, 70] as [number, number],
  lsaFloodMs: 8, fibProgramMs: 12, probeMs: 100,
};

export class SimEngine {
  ifaceDown = false; netem = false; adj: Adj = 'Full'; fib: 'direct' | 'alternate' = 'direct';
  scenario: string | null = null;
  events: NetEvent[] = []; samples: PingSample[] = [];
  private timers: Timer[] = [];
  private seq = 0; private evId = 0; private nextProbe = 0;
  private lossStart: number | null = null; private lossCount = 0;
  pingRunning = false; pingStarted: number | null = null;
  sent = 0; received = 0; lost = 0; rttSum = 0; rttMin: number | null = null; rttMax: number | null = null; rttLast: number | null = null;
  outages: { start: number; end: number | null; lost: number; duration_ms: number | null; open: boolean }[] = [];
  m: Record<string, number | null> = {};
  failMode: FailMode | null = null;
  private epoch = 0;   // each cut/restore starts a new epoch; timers of older epochs do nothing
  version = 0;
  constructor(private rand: () => number = Math.random) {}

  private between(a: number, b: number) { return a + (b - a) * this.rand(); }
  private at(t: number, fn: () => void) { this.timers.push({ at: t, fn }); }
  private ev(ts: number, kind: string, message: string, severity: Severity = 'info', node?: string) {
    this.events.push({ id: `sim-${++this.evId}`, ts: ts / 1000, kind, message, severity, node, source: 'simulated' });
    if (this.events.length > 400) this.events.splice(0, this.events.length - 400);
    this.version++;
  }

  get broken() { return this.ifaceDown || this.netem; }

  startPing(now: number) {
    if (this.pingRunning) return;
    this.pingRunning = true; this.pingStarted = now / 1000; this.nextProbe = now;
    this.sent = this.received = this.lost = 0; this.rttSum = 0; this.rttMin = this.rttMax = this.rttLast = null;
    this.outages = []; this.samples = []; this.lossStart = null; this.lossCount = 0;
    this.ev(now, 'sim_ping_start', 'Simulated continuous ping PC1 → PC2 started (one probe every 100 ms)');
  }

  stopPing(now: number) {
    if (!this.pingRunning) return;
    this.pingRunning = false;
    this.ev(now, 'sim_ping_stop', `Simulated ping stopped: sent ${this.sent}, lost ${this.lost}`);
  }

  cut(now: number, mode: FailMode) {
    if (this.broken) return;
    this.failMode = mode;
    this.m = { cut: now };
    const ep = ++this.epoch;
    if (mode === 'link') {
      this.ifaceDown = true;
      this.ev(now, 'sim_cut', 'R2 eth2 set administratively DOWN — carrier lost on both ends of R2–R3', 'error', 'r2');
      const det = now + this.between(...SIM_TIMING.linkDetectMs);
      this.at(det, () => this.detect(det, 'interface-down event from the kernel', ep));
    } else {
      this.netem = true;
      this.ev(now, 'sim_cut', 'tc netem 100% loss on R2 eth2 and R3 eth2 — interfaces stay UP (silent failure)', 'error', 'r2');
      // last Hello was received somewhere within the previous Hello interval
      const det = now + SIM_TIMING.deadMs - this.between(0, SIM_TIMING.helloMs);
      this.at(det, () => this.detect(det, 'Dead timer (4 s) expired without Hellos', ep));
    }
    this.version++;
  }

  private detect(t: number, why: string, ep: number) {
    if (!this.broken || ep !== this.epoch) return;
    this.adj = 'Down'; this.m.detect = t;
    this.ev(t, 'sim_detect', `R2 and R3: OSPF neighbour Full → Down (${why})`, 'error', 'r2');
    const lsa = t + SIM_TIMING.lsaFloodMs;
    this.at(lsa, () => this.broken && ep === this.epoch && this.ev(lsa, 'sim_lsa', 'New Router-LSAs without the R2–R3 link flooded to R1', 'warn'));
    const spf = lsa + SIM_TIMING.spfInitialMs;
    this.at(spf, () => this.broken && ep === this.epoch && this.ev(spf, 'sim_spf', 'SPF (Dijkstra) recalculated on R1, R2, R3: PC2 LAN via R1, cost 20', 'warn'));
    const fib = spf + SIM_TIMING.fibProgramMs;
    this.at(fib, () => {
      if (!this.broken || ep !== this.epoch) return;
      this.fib = 'alternate'; this.m.fib = fib;
      this.ev(fib, 'sim_fib', 'R2 FIB 172.16.1.0/24: via 10.1.0.10 dev eth2 → via 10.1.0.1 dev eth1', 'warn', 'r2');
      this.ev(fib, 'sim_path', 'Forwarding path PC1 → R2 → R1 → R3 → PC2', 'warn');
    });
  }

  restore(now: number) {
    if (!this.broken) return;
    this.ifaceDown = false; this.netem = false; this.m.restore = now;
    this.ev(now, 'sim_restore', 'R2–R3 link restored (interface UP / netem removed)', 'ok', 'r2');
    const ep = ++this.epoch;
    const alive = () => !this.broken && ep === this.epoch;
    const hello = now + this.between(80, SIM_TIMING.helloMs);
    this.at(hello, () => {
      if (!alive()) return;
      this.adj = '2-Way';
      this.ev(hello, 'sim_hello', 'Hello received on both sides: Init → 2-Way', 'info', 'r2');
    });
    const full = hello + this.between(30, 90);
    this.at(full, () => {
      if (!alive()) return;
      this.adj = 'Full'; this.m.full = full;
      this.ev(full, 'sim_full', 'ExStart → Exchange → Loading → FULL: R2–R3 adjacency established', 'ok', 'r2');
    });
    const spf = full + this.between(50, 450);
    this.at(spf, () => alive() && this.ev(spf, 'sim_spf2', 'SPF recalculated: direct R2–R3 path (cost 10) preferred again', 'info'));
    const back = spf + SIM_TIMING.fibProgramMs;
    this.at(back, () => {
      if (!alive()) return;
      this.fib = 'direct'; this.m.back = back;
      this.ev(back, 'sim_return', 'R2 FIB back to via 10.1.0.10 dev eth2 — path PC1 → R2 → R3 → PC2', 'ok', 'r2');
    });
    this.version++;
  }

  reset(now: number) {
    this.timers = []; this.scenario = null; this.epoch++;
    this.ifaceDown = false; this.netem = false; this.adj = 'Full'; this.fib = 'direct'; this.m = {}; this.failMode = null;
    this.stopPing(now);
    this.ev(now, 'sim_reset', 'Simulation reset to normal operation', 'info');
  }

  /** Full automatic demonstration: normal → failure → convergence → restoration → return. */
  playScenario(now: number, mode: FailMode) {
    this.reset(now);
    this.scenario = mode;
    this.startPing(now);
    const cutAt = now + 3000;
    this.at(cutAt, () => this.cut(cutAt, mode));
    const restoreAt = cutAt + (mode === 'silent' ? 11000 : 7000);
    this.at(restoreAt, () => this.restore(restoreAt));
    const endAt = restoreAt + 6000;
    this.at(endAt, () => { this.scenario = null; this.ev(endAt, 'sim_scenario_end', 'Scenario complete — network back on the primary path', 'ok'); });
  }

  /** Advance simulated time to `now` (ms). */
  advance(now: number) {
    for (;;) {
      this.timers.sort((a, b) => a.at - b.at);
      const nextTimer = this.timers[0]?.at ?? Infinity;
      const nextProbe = this.pingRunning ? this.nextProbe : Infinity;
      const t = Math.min(nextTimer, nextProbe);
      if (t > now) break;
      if (nextProbe <= nextTimer) { this.probe(nextProbe); this.nextProbe += SIM_TIMING.probeMs; }
      else this.timers.shift()!.fn();
    }
  }

  private probe(t: number) {
    const ok = !(this.broken && this.fib === 'direct');
    this.sent++; this.seq++;
    let rtt: number | null = null;
    if (ok) {
      rtt = +(this.between(0.11, 0.2) + (this.fib === 'alternate' ? 0.03 : 0)).toFixed(3);
      this.received++; this.rttSum += rtt; this.rttLast = rtt;
      this.rttMin = this.rttMin === null ? rtt : Math.min(this.rttMin, rtt);
      this.rttMax = this.rttMax === null ? rtt : Math.max(this.rttMax, rtt);
      if (this.lossStart !== null) {
        const o = { start: this.lossStart / 1000, end: t / 1000, lost: this.lossCount, duration_ms: t - this.lossStart, open: false };
        this.outages.push(o); this.m.recovered = t;
        this.ev(t, 'sim_recovered', `Simulated connectivity restored after ${this.lossCount} lost probes (~${Math.round(t - this.lossStart)} ms)`, 'ok', 'pc1');
        this.lossStart = null; this.lossCount = 0;
      }
    } else {
      this.lost++;
      if (this.lossStart === null) { this.lossStart = t; this.ev(t, 'sim_loss', 'Simulated probe lost — outage started', 'error', 'pc1'); }
      this.lossCount++;
    }
    this.samples.push({ seq: this.seq, t: t / 1000, ok, rtt });
    if (this.samples.length > 1200) this.samples.splice(0, this.samples.length - 1200);
    this.version++;
  }

  pingStats(): PingStats {
    return { running: this.pingRunning, started: this.pingStarted, interval_ms: SIM_TIMING.probeMs, dst: '172.16.1.5', sent: this.sent,
      received: this.received, lost: this.lost, loss_pct: this.sent ? +(100 * this.lost / this.sent).toFixed(3) : 0,
      rtt_avg_ms: this.received ? +(this.rttSum / this.received).toFixed(3) : null, rtt_min_ms: this.rttMin, rtt_max_ms: this.rttMax,
      rtt_last_ms: this.rttLast, outages: this.outages, in_outage_since: this.lossStart !== null ? this.lossStart / 1000 : null,
      resolution_ms: SIM_TIMING.probeMs };
  }

  measurement(): Measurement | null {
    const m = this.m;
    if (!m.cut) return null;
    const d = (a?: number | null, b?: number | null) => (a && b ? Math.round((b - a) * 10) / 10 : null);
    const o = this.outages.find((x) => x.start * 1000 >= (m.cut ?? 0) - 1) ?? null;
    return { mode: this.failMode ?? 'link', timestamps: m, ospf_detection_ms: d(m.cut, m.detect), routing_convergence_ms: d(m.cut, m.fib),
      forwarding_recovery_ms: d(m.cut, m.recovered), connectivity_outage: o, adjacency_restore_ms: d(m.restore, m.full),
      route_return_ms: d(m.restore, m.back), monitor_resolution_ms: null, ping_running: this.pingRunning };
  }

  view(topo: Topology): ViewModel {
    const links: ViewModel['links'] = {};
    for (const l of topo.links) {
      let status: LinkStatus = 'up';
      let ospf = l.ospf ? ['Full', 'Full'] : [];
      const reasons: string[] = [];
      if (l.id === topo.paths.test_link) {
        if (this.ifaceDown) { status = 'down'; reasons.push('R2 eth2 admin DOWN (simulated)'); }
        else if (this.netem) { status = 'degraded'; reasons.push('netem 100% loss on both ends (simulated)'); }
        else if (this.adj !== 'Full') { status = 'degraded'; reasons.push('adjacency forming (simulated)'); }
        ospf = [this.adj, this.adj];
      }
      links[l.id] = { status, reasons, ospf };
    }
    const nodes: ViewModel['nodes'] = {};
    for (const n of topo.nodes) nodes[n.id] = { running: true };
    const losing = this.pingRunning && this.lossStart !== null;
    return { source: 'simulated', links, nodes, activePath: this.fib === 'direct' ? topo.paths.primary : topo.paths.backup,
      pathComplete: true, pathSource: 'simulated FIB', traffic: !this.pingRunning ? 'idle' : losing ? 'dropping' : 'flowing', stale: false };
  }
}
