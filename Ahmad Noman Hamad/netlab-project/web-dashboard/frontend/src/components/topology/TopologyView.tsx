// Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
// Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
import { Background, Controls, ReactFlow, ReactFlowProvider, applyNodeChanges, useReactFlow,
  type Edge, type Node, type NodeChange } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { Expand, LayoutGrid, Maximize, Shrink, Tags } from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useT } from '../../i18n';
import type { Topology, ViewModel } from '../../types';
import { HostNode, LinkEdge, RouterNode, STATUS_COLOR, type EdgeData, type EdgeRole, type NodeData } from './elements';

const DEFAULT_POS: Record<string, { x: number; y: number }> = {
  r1: { x: 380, y: 0 }, r2: { x: 90, y: 230 }, r3: { x: 670, y: 230 }, pc1: { x: 90, y: 560 }, pc2: { x: 670, y: 560 },
};
const LAYOUT_KEY = 'shiva-topology-layout-v2';
const nodeTypes = { router: RouterNode, host: HostNode };
const edgeTypes = { link: LinkEdge };

export type Selection = { kind: 'node' | 'link'; id: string } | null;

interface Props {
  topo: Topology; view: ViewModel; selection: Selection; onSelect: (s: Selection) => void; big?: boolean; heightClass?: string;
}

function loadLayout() {
  try { return { ...DEFAULT_POS, ...JSON.parse(localStorage.getItem(LAYOUT_KEY) ?? '{}') }; } catch { return { ...DEFAULT_POS }; }
}

function Inner({ topo, view, selection, onSelect, big = false, heightClass = 'h-[560px]' }: Props) {
  const { t } = useT();
  const rf = useReactFlow();
  const wrap = useRef<HTMLDivElement>(null);
  const [labels, setLabels] = useState(true);
  const [isFs, setFs] = useState(false);
  const [pos] = useState<Record<string, { x: number; y: number }>>(loadLayout);

  // refit whenever the container changes size (window resize, fullscreen, presentation layout)
  useEffect(() => {
    if (!wrap.current) return;
    let timer: number | undefined;
    const ro = new ResizeObserver(() => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => rf.fitView({ padding: big ? 0.06 : 0.12, duration: 200 }), 120);
    });
    ro.observe(wrap.current);
    return () => { ro.disconnect(); window.clearTimeout(timer); };
  }, [rf, big]);

  useEffect(() => {
    const h = () => { setFs(!!document.fullscreenElement); setTimeout(() => rf.fitView({ padding: big ? 0.06 : 0.12, duration: 300 }), 120); };
    document.addEventListener('fullscreenchange', h);
    return () => document.removeEventListener('fullscreenchange', h);
  }, [rf]);

  const path = view.activePath ?? [];
  const onPathNodes = new Set(view.stale ? [] : path);

  // role of every link relative to the current forwarding path
  const roles = useMemo(() => {
    const r: Record<string, { role: EdgeRole; dir: 1 | -1 }> = {};
    let broken = false;
    for (let i = 0; i + 1 < path.length; i++) {
      const [a, b] = [path[i], path[i + 1]];
      const id = [a, b].sort().join('-');
      const l = topo.links.find((x) => x.id === id);
      if (!l) continue;
      const st = view.links[id]?.status ?? 'unknown';
      const dir: 1 | -1 = l.a.node === a ? 1 : -1;
      if (broken) r[id] = { role: 'none', dir };
      else if (st !== 'up') { r[id] = { role: 'dropping', dir }; broken = true; }
      else r[id] = { role: 'active', dir };
    }
    const bk = topo.paths.backup;
    for (let i = 0; i + 1 < bk.length; i++) {
      const id = [bk[i], bk[i + 1]].sort().join('-');
      if (!r[id]) r[id] = { role: 'standby', dir: 1 };
    }
    return r;
  }, [path, topo, view.links]);

  const [nodes, setNodes] = useState<Node[]>([]);
  useEffect(() => {
    setNodes((prev) => topo.nodes.map((n) => {
      const old = prev.find((p) => p.id === n.id);
      return {
        ...(old ?? { id: n.id, type: n.kind, position: pos[n.id] ?? { x: 0, y: 0 } }),
        data: { node: n, running: view.stale ? null : view.nodes[n.id]?.running ?? null, onPath: onPathNodes.has(n.id),
                selected: selection?.kind === 'node' && selection.id === n.id, big, simulated: view.source === 'simulated' } satisfies NodeData,
      };
    }));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [topo, view, selection, big]);

  const edges: Edge[] = useMemo(() => topo.links.map((l) => {
    const st = view.stale ? 'unknown' : view.links[l.id]?.status ?? 'unknown';
    const role = view.stale ? { role: 'none' as EdgeRole, dir: 1 as const } : roles[l.id] ?? { role: 'none' as EdgeRole, dir: 1 as const };
    return {
      id: l.id, source: l.a.node, target: l.b.node, type: 'link',
      data: { link: l, status: st, ospf: view.stale ? ['unknown'] : view.links[l.id]?.ospf ?? [], role: role.role, dir: role.dir,
              traffic: view.traffic !== 'idle' && !view.stale && view.pathComplete, showLabels: labels, big,
              selected: selection?.kind === 'link' && selection.id === l.id, stale: view.stale } satisfies EdgeData,
    };
  }), [topo, view, roles, labels, big, selection]);

  const onNodesChange = useCallback((ch: NodeChange[]) => {
    setNodes((ns) => {
      const next = applyNodeChanges(ch, ns);
      if (ch.some((c) => c.type === 'position' && !c.dragging)) {
        const layout: Record<string, { x: number; y: number }> = {};
        next.forEach((n) => { layout[n.id] = n.position; });
        localStorage.setItem(LAYOUT_KEY, JSON.stringify(layout));
      }
      return next;
    });
  }, []);

  const resetLayout = () => {
    localStorage.removeItem(LAYOUT_KEY);
    setNodes((ns) => ns.map((n) => ({ ...n, position: DEFAULT_POS[n.id] ?? n.position })));
    setTimeout(() => rf.fitView({ padding: big ? 0.06 : 0.12, duration: 300 }), 50);
  };
  const toggleFs = () => {
    if (document.fullscreenElement) void document.exitFullscreen();
    else void wrap.current?.requestFullscreen();
  };

  const Btn = ({ onClick, title, children }: { onClick: () => void; title: string; children: React.ReactNode }) => (
    <button onClick={onClick} title={title} aria-label={title}
      className="flex items-center gap-1.5 rounded-lg border border-[#1e2a44] bg-[#0d1626]/90 px-2.5 py-1.5 text-xs text-slate-200 hover:border-cyan-500/60 hover:text-cyan-200">
      {children}<span className="hidden xl:inline">{title}</span>
    </button>
  );

  return (
    <div ref={wrap} dir="ltr" className={`relative overflow-hidden rounded-xl border border-[#1e2a44] bg-[#060a12] ${isFs ? 'h-screen' : heightClass}`}>
      <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} edgeTypes={edgeTypes} onNodesChange={onNodesChange}
        onNodeClick={(_, n) => onSelect({ kind: 'node', id: n.id })} onEdgeClick={(_, e) => onSelect({ kind: 'link', id: e.id })}
        onPaneClick={() => onSelect(null)} fitView fitViewOptions={{ padding: big ? 0.06 : 0.12 }} minZoom={0.3} maxZoom={2.5}
        nodesConnectable={false} elementsSelectable={false} proOptions={{ hideAttribution: true }}>
        <Background color="#14203a" gap={22} size={1.2} />
        <Controls showInteractive={false} position="bottom-right" />
      </ReactFlow>
      <div className="absolute end-3 top-3 z-10 flex flex-wrap justify-end gap-1.5">
        <Btn onClick={() => rf.fitView({ padding: big ? 0.06 : 0.12, duration: 300 })} title={t('fit')}><Expand size={14} /></Btn>
        <Btn onClick={resetLayout} title={t('resetLayout')}><LayoutGrid size={14} /></Btn>
        <Btn onClick={() => setLabels((v) => !v)} title={t('labels')}><Tags size={14} /></Btn>
        <Btn onClick={toggleFs} title={t('fullscreen')}>{isFs ? <Shrink size={14} /> : <Maximize size={14} />}</Btn>
      </div>
      <div className="absolute start-3 top-3 z-10 flex flex-col gap-1">
        <span className={`w-fit rounded-md px-2 py-0.5 text-[11px] font-bold tracking-wider ${view.source === 'simulated' ? 'bg-amber-500/20 text-amber-300 ring-1 ring-amber-500/40' : 'bg-cyan-500/15 text-cyan-300 ring-1 ring-cyan-500/40'}`}>
          {view.source === 'simulated' ? t('simulated') : t('liveTag')}
        </span>
        <div className="rounded-lg border border-[#1e2a44] bg-[#0b1322]/90 px-2.5 py-1.5 text-xs">
          <div className="text-slate-400">{t('currentPath')} <span className="text-slate-500">({view.pathSource})</span></div>
          <div className="mono font-semibold text-cyan-300">
            {view.stale ? '—' : path.length ? path.map((x) => x.toUpperCase()).join(' → ') : '—'}
            {!view.stale && !view.pathComplete && <span className="ms-1 text-red-400">(incomplete)</span>}
          </div>
        </div>
      </div>
      <div className="absolute bottom-3 start-3 z-10 flex flex-wrap gap-3 rounded-lg border border-[#1e2a44] bg-[#0b1322]/90 px-3 py-1.5 text-[11px] text-slate-300">
        {([['up', t('healthy')], ['down', t('failed')], ['degraded', t('degraded')], ['unknown', t('unknown')]] as const).map(([k, label]) => (
          <span key={k} className="flex items-center gap-1.5"><span className="h-1 w-5 rounded" style={{ background: STATUS_COLOR[k] }} />{label}</span>
        ))}
        <span className="flex items-center gap-1.5"><span className="h-1 w-5 rounded border-t-2 border-dashed border-amber-500" />{t('standby')}</span>
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full bg-cyan-400" />{t('packets')}</span>
      </div>
    </div>
  );
}

export default function TopologyView(p: Props) {
  return <ReactFlowProvider><Inner {...p} /></ReactFlowProvider>;
}
