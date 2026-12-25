// Sh!Va Interactive Network Dashboard - simulation engine tests
import { describe, expect, it } from 'vitest';
import topo from '../data/topology.json';
import type { Topology } from '../types';
import { SimEngine } from './engine';

const T = topo as unknown as Topology;
const seeded = () => { let x = 42; return () => ((x = (x * 16807) % 2147483647) / 2147483647); };

describe('SimEngine', () => {
  it('starts on the primary path with every link healthy', () => {
    const e = new SimEngine(seeded());
    const v = e.view(T);
    expect(v.source).toBe('simulated');
    expect(v.activePath).toEqual(['pc1', 'r2', 'r3', 'pc2']);
    expect(Object.values(v.links).every((l) => l.status === 'up')).toBe(true);
  });

  it('physical failure converges to the R1 path quickly with few losses, then returns', () => {
    const e = new SimEngine(seeded());
    e.startPing(0); e.advance(2000);
    e.cut(2000, 'link');
    expect(e.view(T).links['r2-r3'].status).toBe('down');
    e.advance(2500);
    expect(e.view(T).activePath).toEqual(['pc1', 'r2', 'r1', 'r3', 'pc2']);
    const m = e.measurement()!;
    expect(m.ospf_detection_ms!).toBeLessThan(100);
    expect(e.lost).toBeLessThanOrEqual(2);
    e.restore(6000); e.advance(9000);
    expect(e.view(T).activePath).toEqual(['pc1', 'r2', 'r3', 'pc2']);
    expect(e.view(T).links['r2-r3'].status).toBe('up');
    expect(e.events.every((x) => x.source === 'simulated')).toBe(true);
  });

  it('silent failure keeps interfaces up and is detected by the 4 s dead timer', () => {
    const e = new SimEngine(seeded());
    e.startPing(0); e.cut(1000, 'silent'); e.advance(2000);
    expect(e.view(T).links['r2-r3'].status).toBe('degraded');
    expect(e.view(T).activePath).toEqual(['pc1', 'r2', 'r3', 'pc2']);   // not converged yet
    e.advance(6000);
    const m = e.measurement()!;
    expect(m.ospf_detection_ms!).toBeGreaterThanOrEqual(3000);
    expect(m.ospf_detection_ms!).toBeLessThanOrEqual(4000);
    expect(e.lost).toBeGreaterThan(25);
    expect(e.view(T).activePath).toEqual(['pc1', 'r2', 'r1', 'r3', 'pc2']);
  });

  it('a restore before detection cancels stale timers', () => {
    const e = new SimEngine(seeded());
    e.cut(0, 'silent'); e.restore(1000); e.advance(10000);
    expect(e.view(T).activePath).toEqual(['pc1', 'r2', 'r3', 'pc2']);
    expect(e.events.some((x) => x.kind === 'sim_detect')).toBe(false);
  });

  it('full scenario ends back on the primary path', () => {
    const e = new SimEngine(seeded());
    e.playScenario(0, 'silent'); e.advance(30000);
    expect(e.scenario).toBeNull();
    expect(e.view(T).activePath).toEqual(['pc1', 'r2', 'r3', 'pc2']);
    expect(e.events.some((x) => x.kind === 'sim_scenario_end')).toBe(true);
  });
});
