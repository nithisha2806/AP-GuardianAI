import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Search, Sparkles, X } from 'lucide-react';
import { api, formatINR } from '../api/client';

const QUICK_ROUTES = [
  { label: 'Executive Dashboard', path: '/', tag: 'Overview' },
  { label: 'Judge Demo & Forensics Mode', path: '/demo', tag: 'Demo' },
  { label: 'Invoice Investigation Workspace (Split-Screen)', path: '/investigate', tag: 'Workspace' },
  { label: 'Human Approval Centre (HITL)', path: '/approvals', tag: 'HITL' },
  { label: 'Hindsight Memory Explorer', path: '/memory', tag: 'Memory' },
  { label: 'Financial Relationship Graph (Neo4j)', path: '/graph', tag: 'GraphRAG' },
  { label: 'Fraud & BEC Investigation Centre', path: '/fraud', tag: 'Security' },
  { label: 'Voice Verification Centre (Twilio)', path: '/voice', tag: 'Voice' },
  { label: 'Document Intelligence & BBox Upload', path: '/documents', tag: 'OCR/VLM' },
  { label: 'MCP Tool Activity Inspector', path: '/mcp', tag: 'MCP' },
  { label: 'Analytics & Evaluation Charts', path: '/analytics', tag: 'Charts' },
  { label: 'Policy Management & Drift Detector', path: '/policies', tag: 'Governance' },
  { label: 'Settings & Integration Diagnostics', path: '/settings', tag: 'System' },
];

export const CommandPalette: React.FC<{ open: boolean; onClose: () => void }> = ({ open, onClose }) => {
  const [query, setQuery] = useState('');
  const [invoices, setInvoices] = useState<any[]>([]);
  const navigate = useNavigate();

  useEffect(() => {
    if (open) {
      setQuery('');
      api.getInvoices().then(setInvoices).catch(() => {});
    }
  }, [open]);

  if (!open) return null;

  const q = query.trim().toLowerCase();
  const matchedRoutes = QUICK_ROUTES.filter((r) => r.label.toLowerCase().includes(q) || r.tag.toLowerCase().includes(q));
  const matchedInvoices = invoices.filter(
    (i) => i.invoice_number.toLowerCase().includes(q) || (i.vendor_name || '').toLowerCase().includes(q)
  );

  const go = (path: string) => {
    navigate(path);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-start justify-center pt-20 p-4" onClick={onClose}>
      <div
        className="card-surface rounded-2xl w-full max-w-xl shadow-2xl overflow-hidden border border-slate-300 dark:border-slate-700"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-2.5 px-4 py-3 border-b border-slate-200 dark:border-slate-800">
          <Search className="w-4 h-4 text-blue-500" />
          <input
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search pages, invoices (INV-2026-...), vendors, or workflows..."
            className="flex-1 bg-transparent text-sm outline-none"
          />
          <button onClick={onClose} className="p-1 rounded hover:bg-slate-200 dark:hover:bg-slate-800">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="max-h-96 overflow-y-auto p-3 space-y-4 text-xs">
          {matchedInvoices.length > 0 && (
            <div className="space-y-1">
              <div className="px-2 text-[10px] font-semibold uppercase tracking-wider text-muted">Invoices</div>
              {matchedInvoices.slice(0, 5).map((inv) => (
                <button
                  key={inv.id}
                  onClick={() => go(`/investigate/${inv.id}`)}
                  className="w-full flex items-center justify-between px-3 py-2 rounded-lg hover:bg-blue-600/10 text-left"
                >
                  <div>
                    <span className="font-mono font-bold text-blue-500">{inv.invoice_number}</span>
                    <span className="ml-2 font-medium">{inv.vendor_name}</span>
                  </div>
                  <span className="font-mono text-muted">{formatINR(inv.total_amount)}</span>
                </button>
              ))}
            </div>
          )}

          <div className="space-y-1">
            <div className="px-2 text-[10px] font-semibold uppercase tracking-wider text-muted">Workspaces & Modules</div>
            {matchedRoutes.map((r) => (
              <button
                key={r.path}
                onClick={() => go(r.path)}
                className="w-full flex items-center justify-between px-3 py-2 rounded-lg hover:bg-blue-600/10 text-left"
              >
                <span className="flex items-center gap-2 font-medium">
                  <Sparkles className="w-3.5 h-3.5 text-blue-500" /> {r.label}
                </span>
                <span className="inline-flex items-center gap-1 text-[10px] font-mono text-muted">
                  {r.tag} <ArrowRight className="w-3 h-3" />
                </span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
