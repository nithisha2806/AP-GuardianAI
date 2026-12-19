import React, { useMemo, useState } from 'react';
import { Eye, EyeOff, RotateCcw, ShieldAlert, ZoomIn, ZoomOut } from 'lucide-react';

interface GraphNode {
  id: string;
  label: string;
  type: string;
  properties: Record<string, any>;
}

interface GraphEdge {
  source: string;
  target: string;
  type: string;
}

const TYPE_COLORS: Record<string, string> = {
  Vendor: '#3b82f6',
  Invoice: '#0ea5e9',
  PurchaseOrder: '#6366f1',
  GoodsReceipt: '#10b981',
  Contract: '#8b5cf6',
  BankAccount: '#f59e0b',
  TaxIdentifier: '#64748b',
  ApprovedContact: '#14b8a6',
  HistoricalException: '#ef4444',
  Project: '#ec4899',
  PaymentRecord: '#22c55e',
};

export const KnowledgeGraphCanvas: React.FC<{ nodes: GraphNode[]; edges: GraphEdge[] }> = ({ nodes, edges }) => {
  const [selected, setSelected] = useState<GraphNode | null>(null);
  const [zoom, setZoom] = useState(1);
  const [showEdgeLabels, setShowEdgeLabels] = useState(false);
  const [focusFraudOnly, setFocusFraudOnly] = useState(false);
  const [hiddenTypes, setHiddenTypes] = useState<Set<string>>(new Set());

  const toggleType = (t: string) => {
    setHiddenTypes((prev) => {
      const next = new Set(prev);
      if (next.has(t)) next.delete(t);
      else next.add(t);
      return next;
    });
  };

  const filtered = useMemo(() => {
    let activeNodes = nodes.filter((n) => !hiddenTypes.has(n.type));
    if (focusFraudOnly) {
      const suspiciousIds = new Set<string>();
      edges.forEach((e) => {
        if (e.type.includes('SUSPICIOUS') || e.type.includes('EXCEPTION') || e.target.includes('6610') || e.source.includes('NEXUS') || e.source.includes('VERTEX') || e.source.includes('ORION')) {
          suspiciousIds.add(e.source);
          suspiciousIds.add(e.target);
        }
      });
      activeNodes = activeNodes.filter((n) => suspiciousIds.has(n.id));
    }
    const idSet = new Set(activeNodes.map((n) => n.id));
    const activeEdges = edges.filter((e) => idSet.has(e.source) && idSet.has(e.target));
    return { activeNodes, activeEdges };
  }, [nodes, edges, hiddenTypes, focusFraudOnly]);

  const layout = useMemo(() => {
    const W = 980;
    const H = 540;
    const byType: Record<string, GraphNode[]> = {};
    filtered.activeNodes.forEach((n) => {
      byType[n.type] = byType[n.type] || [];
      byType[n.type].push(n);
    });
    const types = Object.keys(byType);
    const pos: Record<string, { x: number; y: number }> = {};

    types.forEach((t, ti) => {
      const group = byType[t];
      const angleBase = (ti / Math.max(1, types.length)) * Math.PI * 2;
      const rx = 340;
      const ry = 200;
      group.forEach((n, ni) => {
        const spread = (ni - (group.length - 1) / 2) * 0.24;
        const rScale = 0.7 + (ni % 2) * 0.28;
        pos[n.id] = {
          x: W / 2 + Math.cos(angleBase + spread) * rx * rScale,
          y: H / 2 + Math.sin(angleBase + spread) * ry * rScale,
        };
      });
    });
    return { W, H, pos };
  }, [filtered.activeNodes]);

  return (
    <div className="space-y-3">
      {/* Interactive Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-1.5 text-[11px]">
          {Object.entries(TYPE_COLORS).map(([t, col]) => {
            const hidden = hiddenTypes.has(t);
            return (
              <button
                key={t}
                type="button"
                onClick={() => toggleType(t)}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full transition border ${
                  hidden ? 'opacity-40 border-transparent muted-surface' : 'border-slate-300 dark:border-slate-700 muted-surface'
                }`}
                title="Click to toggle entity visibility"
              >
                <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: col }} />
                {t}
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-1.5 text-xs">
          <button
            type="button"
            onClick={() => setFocusFraudOnly((v) => !v)}
            className={`inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg font-semibold border ${
              focusFraudOnly ? 'bg-rose-600 text-white border-rose-600' : 'muted-surface border-transparent'
            }`}
          >
            <ShieldAlert className="w-3.5 h-3.5" /> {focusFraudOnly ? 'Showing Risk Cluster' : 'Focus Risk Cluster'}
          </button>
          <button
            type="button"
            onClick={() => setShowEdgeLabels((v) => !v)}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg muted-surface"
          >
            {showEdgeLabels ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />} Edge Labels
          </button>
          <button type="button" onClick={() => setZoom((z) => Math.max(0.7, +(z - 0.15).toFixed(2)))} className="p-1.5 rounded-lg muted-surface">
            <ZoomOut className="w-3.5 h-3.5" />
          </button>
          <button type="button" onClick={() => setZoom((z) => Math.min(1.8, +(z + 0.15).toFixed(2)))} className="p-1.5 rounded-lg muted-surface">
            <ZoomIn className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={() => {
              setZoom(1);
              setFocusFraudOnly(false);
              setHiddenTypes(new Set());
            }}
            className="p-1.5 rounded-lg muted-surface"
            title="Reset Graph"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* SVG Canvas */}
      <div className="border border-slate-200 dark:border-slate-800 rounded-xl overflow-auto bg-slate-950">
        <svg
          viewBox={`0 0 ${layout.W} ${layout.H}`}
          className="w-full h-[490px] transition-transform duration-150"
          style={{ transform: `scale(${zoom})`, transformOrigin: 'center center' }}
        >
          <defs>
            <marker id="arrow" markerWidth="6" markerHeight="6" refX="15" refY="3" orient="auto">
              <path d="M0,0 L0,6 L6,3 z" fill="#64748b" />
            </marker>
          </defs>

          {filtered.activeEdges.map((e, i) => {
            const s = layout.pos[e.source];
            const t = layout.pos[e.target];
            if (!s || !t) return null;
            const isSusp = e.type.includes('SUSPICIOUS') || e.type.includes('EXCEPTION');
            const isSelectedEdge = selected && (e.source === selected.id || e.target === selected.id);
            return (
              <g key={i}>
                <line
                  x1={s.x}
                  y1={s.y}
                  x2={t.x}
                  y2={t.y}
                  stroke={isSusp ? '#ef4444' : isSelectedEdge ? '#38bdf8' : '#334155'}
                  strokeWidth={isSusp || isSelectedEdge ? 2.2 : 1.2}
                  strokeDasharray={isSusp ? '5 3' : undefined}
                  markerEnd="url(#arrow)"
                />
                {(showEdgeLabels || isSelectedEdge) && (
                  <text
                    x={(s.x + t.x) / 2}
                    y={(s.y + t.y) / 2 - 4}
                    textAnchor="middle"
                    fill={isSusp ? '#fca5a5' : '#94a3b8'}
                    fontSize="8"
                    fontWeight="600"
                  >
                    {e.type}
                  </text>
                )}
              </g>
            );
          })}

          {filtered.activeNodes.map((n) => {
            const p = layout.pos[n.id];
            if (!p) return null;
            const col = TYPE_COLORS[n.type] || '#64748b';
            const isSel = selected?.id === n.id;
            const isSusp = n.label.includes('Unverified') || n.type === 'HistoricalException' || n.id.includes('6610');
            return (
              <g key={n.id} onClick={() => setSelected(n)} className="cursor-pointer">
                {isSusp && <circle cx={p.x} cy={p.y} r={18} fill="none" stroke="#ef4444" strokeWidth={2} strokeDasharray="3 2" />}
                <circle cx={p.x} cy={p.y} r={isSel ? 15 : 11} fill={col} stroke={isSel ? '#ffffff' : '#0f172a'} strokeWidth={2} />
                <text x={p.x} y={p.y + 22} textAnchor="middle" fill="#e2e8f0" fontSize="9.5" fontWeight="600">
                  {n.label.length > 24 ? n.label.slice(0, 22) + '…' : n.label}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {selected && (
        <div className="p-3.5 rounded-xl muted-surface text-xs flex items-center justify-between gap-4 border border-blue-500/30">
          <div>
            <span className="font-semibold text-blue-500">{selected.type}</span> •{' '}
            <span className="font-mono font-semibold">{selected.id}</span> — {selected.label}
            <div className="text-muted mt-1 font-mono">{JSON.stringify(selected.properties)}</div>
          </div>
          <button onClick={() => setSelected(null)} className="px-2.5 py-1 rounded-lg border border-slate-300 dark:border-slate-700">
            Close
          </button>
        </div>
      )}
    </div>
  );
};
