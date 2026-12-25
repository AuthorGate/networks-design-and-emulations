// Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
// Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
import { BaseEdge, EdgeLabelRenderer, Handle, Position, useInternalNode, type EdgeProps, type NodeProps } from '@xyflow/react';
import { Monitor } from 'lucide-react';
import type { LinkStatus, TopoLink, TopoNode } from '../../types';

export const STATUS_COLOR: Record<LinkStatus, string> = { up: '#22c55e', down: '#ef4444', degraded: '#f59e0b', unknown: '#64748b' };

export interface NodeData extends Record<string, unknown> {
  node: TopoNode; running: boolean | null; onPath: boolean; selected: boolean; big: boolean; simulated: boolean;
}

function RouterGlyph({ color, size }: { color: string; size: number }) {
  // classic router symbol: cylinder seen from above with four direction arrows
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden>
      <defs>
        <linearGradient id="rg" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" stopColor="#13304a" /><stop offset="1" stopColor="#0a1a2c" />
        </linearGradient>
      </defs>
      <ellipse cx="32" cy="40" rx="26" ry="11" fill="#081423" stroke={color} strokeWidth="2" />
      <rect x="6" y="24" width="52" height="16" fill="url(#rg)" />
      <line x1="6" y1="24" x2="6" y2="40" stroke={color} strokeWidth="2" />
      <line x1="58" y1="24" x2="58" y2="40" stroke={color} strokeWidth="2" />
      <ellipse cx="32" cy="24" rx="26" ry="11" fill="#0f2740" stroke={color} strokeWidth="2" />
      <g stroke={color} strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" fill="none">
        <path d="M20 20l7 4M20 20l1 4M20 20l4-1" />
        <path d="M44 28l-7-4M44 28l-1-4M44 28l-4 1" />
        <path d="M40 16l-6 4M40 16l-4 0M40 16l0 3" />
        <path d="M24 32l6-4M24 32l4 0M24 32l0-3" />
      </g>
    </svg>
  );
}

function statusOf(running: boolean | null) {
  return running === true ? STATUS_COLOR.up : running === false ? STATUS_COLOR.down : STATUS_COLOR.unknown;
}

export function RouterNode({ data }: NodeProps) {
  const d = data as NodeData;
  const c = statusOf(d.running);
  const size = d.big ? 76 : 60;
  return (
    <div className="relative flex flex-col items-center select-none" style={{ width: d.big ? 150 : 120 }}>
      <Handle type="target" position={Position.Top} style={{ left: '50%', top: size / 2 }} />
      <Handle type="source" position={Position.Top} style={{ left: '50%', top: size / 2 }} />
      {d.onPath && <span className="pulse-ring absolute rounded-full border-2 border-cyan-400" style={{ width: size, height: size, top: 0 }} />}
      <div className={`rounded-full p-1 transition ${d.selected ? 'ring-2 ring-cyan-300' : ''}`}
           style={{ boxShadow: d.onPath ? '0 0 24px rgba(34,211,238,.45)' : '0 0 12px rgba(0,0,0,.5)' }}>
        <RouterGlyph color={d.onPath ? '#22d3ee' : '#7dd3fc'} size={size - 8} />
      </div>
      <div className="mt-1 flex items-center gap-1.5 rounded-md border border-[#1e2a44] bg-[#0b1322]/95 px-2 py-0.5">
        <span className="h-2 w-2 rounded-full" style={{ background: c, boxShadow: `0 0 6px ${c}` }} />
        <span className={`font-bold tracking-wide text-white ${d.big ? 'text-base' : 'text-sm'}`}>{d.node.label}</span>
      </div>
      <div className={`mono relative z-10 mt-0.5 whitespace-nowrap rounded bg-[#060a12]/90 px-1 text-slate-400 ${d.big ? 'text-xs' : 'text-[10px]'}`}>RID {d.node.router_id}</div>
    </div>
  );
}

export function HostNode({ data }: NodeProps) {
  const d = data as NodeData;
  const c = statusOf(d.running);
  const size = d.big ? 64 : 52;
  const ip = d.node.interfaces[0]?.ip;
  return (
    <div className="relative flex flex-col items-center select-none" style={{ width: d.big ? 150 : 120 }}>
      <Handle type="target" position={Position.Top} style={{ left: '50%', top: size / 2 }} />
      <Handle type="source" position={Position.Top} style={{ left: '50%', top: size / 2 }} />
      <div className={`flex items-center justify-center rounded-xl border bg-[#0b1626] ${d.selected ? 'ring-2 ring-cyan-300' : ''}`}
           style={{ width: size, height: size, borderColor: d.onPath ? '#22d3ee' : '#1e3a5f',
                    boxShadow: d.onPath ? '0 0 22px rgba(34,211,238,.4)' : 'none' }}>
        <Monitor size={size * 0.55} color={d.onPath ? '#22d3ee' : '#93c5fd'} strokeWidth={1.6} />
      </div>
      <div className="mt-1 flex items-center gap-1.5 rounded-md border border-[#1e2a44] bg-[#0b1322]/95 px-2 py-0.5">
        <span className="h-2 w-2 rounded-full" style={{ background: c, boxShadow: `0 0 6px ${c}` }} />
        <span className={`font-bold text-white ${d.big ? 'text-base' : 'text-sm'}`}>{d.node.label}</span>
      </div>
      <div className={`mono relative z-10 mt-0.5 whitespace-nowrap rounded bg-[#060a12]/90 px-1 text-slate-400 ${d.big ? 'text-xs' : 'text-[10px]'}`}>{ip} · gw {d.node.gateway?.split('/')[0]}</div>
    </div>
  );
}

export type EdgeRole = 'active' | 'dropping' | 'standby' | 'none';
export interface EdgeData extends Record<string, unknown> {
  link: TopoLink; status: LinkStatus; ospf: string[]; role: EdgeRole; dir: 1 | -1; traffic: boolean;
  showLabels: boolean; big: boolean; selected: boolean; stale: boolean;
}

function center(n: ReturnType<typeof useInternalNode>, big: boolean) {
  if (!n) return { x: 0, y: 0 };
  const w = n.measured?.width ?? 120;
  const icon = (n.type === 'router' ? (big ? 76 : 60) : (big ? 64 : 52)) / 2;
  return { x: n.internals.positionAbsolute.x + w / 2, y: n.internals.positionAbsolute.y + icon };
}

export function LinkEdge({ id, source, target, data }: EdgeProps) {
  const d = data as EdgeData;
  const s = center(useInternalNode(source), d.big);
  const t = center(useInternalNode(target), d.big);
  const path = `M${s.x},${s.y} L${t.x},${t.y}`;
  const fwd = d.dir === 1 ? path : `M${t.x},${t.y} L${s.x},${s.y}`;
  const rev = d.dir === 1 ? `M${t.x},${t.y} L${s.x},${s.y}` : path;
  const color = STATUS_COLOR[d.status];
  const at = (f: number) => ({ x: s.x + (t.x - s.x) * f, y: s.y + (t.y - s.y) * f });
  const mid = at(0.5);
  // end labels sit a fixed distance from each node centre (clear of the node's own labels)
  const len = Math.hypot(t.x - s.x, t.y - s.y) || 1;
  const endF = Math.min(0.4, (d.big ? 122 : 100) / len);
  const width = d.role === 'active' ? 5 : d.role === 'dropping' ? 5 : 3;
  const dashed = d.role === 'standby' || d.status === 'degraded' || d.status === 'unknown';
  // source end of the link in React Flow = data.link.a when a is the source node
  const endA = d.link.a.node === source ? d.link.a : d.link.b;
  const endB = d.link.a.node === source ? d.link.b : d.link.a;
  const adj = d.ospf?.[0];
  const adjColor = adj === 'Full' ? STATUS_COLOR.up : adj === 'unknown' || !adj ? STATUS_COLOR.unknown : STATUS_COLOR.down;
  const cost = endA.cost ?? endB.cost;
  const fs = d.big ? 'text-[12px]' : 'text-[10px]';
  return (
    <>
      {d.role === 'active' && <path d={path} stroke="#22d3ee" strokeOpacity={0.25} strokeWidth={16} fill="none" />}
      <BaseEdge id={id} path={path} interactionWidth={24}
        style={{ stroke: d.role === 'standby' && d.status === 'up' ? '#f59e0b' : color, strokeWidth: width,
                 strokeDasharray: dashed ? '8 6' : undefined, opacity: d.role === 'none' && d.status === 'up' ? 0.75 : 1,
                 filter: d.selected ? 'drop-shadow(0 0 6px #22d3ee)' : undefined }} />
      {d.role === 'active' && <path d={fwd} stroke="#a5f3fc" strokeWidth={2} strokeDasharray="4 8" fill="none" className="flow-dash" />}
      {d.traffic && d.role === 'active' && [0, 0.4, 0.8].map((b) => (
        <circle key={b} r={d.big ? 6 : 5} fill="#22d3ee" style={{ filter: 'drop-shadow(0 0 5px #22d3ee)' }}>
          <animateMotion dur="1.2s" repeatCount="indefinite" begin={`${b}s`} path={fwd} />
        </circle>
      ))}
      {d.traffic && d.role === 'active' && [0.2, 0.8].map((b) => (
        <circle key={`r${b}`} r={3} fill="#4ade80" opacity={0.8}>
          <animateMotion dur="1.2s" repeatCount="indefinite" begin={`${b}s`} path={rev} />
        </circle>
      ))}
      {d.traffic && d.role === 'dropping' && [0, 0.5].map((b) => (
        <circle key={`d${b}`} r={d.big ? 6 : 5} fill="#ef4444">
          <animateMotion dur="1s" repeatCount="indefinite" begin={`${b}s`} path={fwd} keyPoints="0;0.5" keyTimes="0;1" calcMode="linear" />
          <animate attributeName="opacity" values="1;1;0" keyTimes="0;0.8;1" dur="1s" begin={`${b}s`} repeatCount="indefinite" />
        </circle>
      ))}
      <EdgeLabelRenderer>
        {(d.status === 'down' || d.status === 'degraded') && !d.stale && (
          <div className="nodrag nopan pointer-events-none absolute z-10" style={{ transform: `translate(-50%,-50%) translate(${mid.x}px,${mid.y - (d.showLabels ? 26 : 0)}px)` }}>
            <div className={`flex items-center gap-1 rounded-md border px-2 py-0.5 font-bold ${d.big ? 'text-sm' : 'text-xs'}`}
                 style={{ borderColor: color, color, background: '#1a0d10' }}>
              {d.status === 'down' ? '✕ LINK DOWN' : '⚠ SILENT / NO OSPF'}
            </div>
          </div>
        )}
        {d.showLabels && (
          <>
            {[{ e: endA, p: at(endF) }, { e: endB, p: at(1 - endF) }].map(({ e, p }) => (
              <div key={e.node} className={`nodrag nopan pointer-events-none absolute mono rounded border border-[#1e2a44] bg-[#0a1220]/95 px-1.5 py-px text-slate-300 ${fs}`}
                   style={{ transform: `translate(-50%,-50%) translate(${p.x}px,${p.y}px)` }}>
                <span className="text-cyan-300">{e.ifname}</span> {e.ip}
              </div>
            ))}
            <div className={`nodrag nopan pointer-events-none absolute flex items-center gap-1 rounded-full border border-[#1e2a44] bg-[#0a1220]/95 px-2 py-px text-slate-300 ${fs}`}
                 style={{ transform: `translate(-50%,-50%) translate(${mid.x}px,${mid.y + (d.status === 'up' ? 0 : 4)}px)` }}>
              {d.link.ospf ? (
                <>
                  <span className="h-1.5 w-1.5 rounded-full" style={{ background: adjColor }} />
                  <span>OSPF {d.stale ? '?' : adj ?? '?'}</span>
                  {cost != null && <span className="text-slate-500">· cost {cost}</span>}
                </>
              ) : (<span>{d.link.subnet} · passive</span>)}
            </div>
          </>
        )}
      </EdgeLabelRenderer>
    </>
  );
}
