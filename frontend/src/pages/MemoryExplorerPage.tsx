import React, { useEffect, useState } from 'react';
import { AlertTriangle, Brain, CheckCircle2, Search } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../api/client';
import { useDemoPresenter } from '../context/DemoPresenterContext';

export const MemoryExplorerPage: React.FC = () => {
  const presenter = useDemoPresenter();
  const [data, setData] = useState<any>(null);
  const [charts, setCharts] = useState<any>(null);
  const [vendorFilter, setVendorFilter] = useState('');
  const [query, setQuery] = useState('unit price discrepancy contract rate');
  const [mode, setMode] = useState<'recall' | 'reflect'>('reflect');
  const [queryResult, setQueryResult] = useState<any>(null);

  useEffect(() => {
    api.getMemoryBanks().then(setData);
    api.getAnalyticsCharts().then(setCharts);
  }, []);

  // Auto-run live Hindsight REFLECT during Guided Video Tour
  useEffect(() => {
    if (!presenter.active) return;
    if (presenter.steps[presenter.stepIdx]?.id === 'hindsight-banks' && presenter.stepElapsedSec === 2) {
      setVendorFilter('VND-ABC-03');
      setMode('reflect');
      api.queryMemory({ vendor_id: 'VND-ABC-03', query, mode: 'reflect' }).then(setQueryResult).catch(() => {});
    }
  }, [presenter.active, presenter.stepIdx, presenter.stepElapsedSec]);

  const runQuery = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await api.queryMemory({
      vendor_id: vendorFilter || undefined,
      query,
      mode,
    });
    setQueryResult(res);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <Brain className="w-5 h-5 text-purple-500" /> Hindsight Self-Learning Memory Explorer
          </h1>
          <p className="text-xs text-muted">
            Org & vendor-isolated memory banks supporting Retain, Recall, Reflect, and Memory Conflict Detection.
          </p>
        </div>
        {data?.backend && (
          <span className={`px-3 py-1 rounded-full text-xs font-semibold ${
            data.backend.connected_live ? 'bg-emerald-500/20 text-emerald-400' : 'bg-purple-500/20 text-purple-400'
          }`}>
            Backend: {data.backend.mode}
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 card-surface rounded-xl p-4 space-y-3">
          <div className="text-xs font-semibold uppercase tracking-wider text-muted">Isolated Hindsight Memory Banks</div>
          <div className="flex flex-wrap gap-2">
            {(data?.banks || []).map((b: any) => (
              <div key={b.bank_id} className="px-3 py-2 rounded-xl muted-surface text-xs">
                <span className="font-mono font-semibold text-purple-400">{b.bank_id}</span>
                <span className="ml-2 text-muted">({b.entry_count} entries)</span>
              </div>
            ))}
          </div>
          <form onSubmit={runQuery} className="flex flex-wrap gap-2 items-center pt-2">
            <select
              value={vendorFilter}
              onChange={(e) => setVendorFilter(e.target.value)}
              className="px-3 py-2 rounded-lg text-xs border border-slate-300 dark:border-slate-700 bg-transparent"
            >
              <option value="" className="bg-slate-900">Policy + All Org Banks</option>
              <option value="VND-ABC-03" className="bg-slate-900">Isolated Bank: VND-ABC-03 (ABC Tech)</option>
              <option value="VND-APEX-01" className="bg-slate-900">Isolated Bank: VND-APEX-01 (Apex)</option>
              <option value="VND-NEXUS-02" className="bg-slate-900">Isolated Bank: VND-NEXUS-02 (Nexus)</option>
            </select>

            <select
              value={mode}
              onChange={(e) => setMode(e.target.value as any)}
              className="px-3 py-2 rounded-lg text-xs border border-slate-300 dark:border-slate-700 bg-transparent"
            >
              <option value="reflect" className="bg-slate-900">REFLECT (Reason + Conflict Check)</option>
              <option value="recall" className="bg-slate-900">RECALL (Retrieve Relevant Memories)</option>
            </select>

            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="flex-1 min-w-[200px] px-3 py-2 rounded-lg text-xs border border-slate-300 dark:border-slate-700 bg-transparent"
              placeholder="Ask Hindsight memory..."
            />
            <button type="submit" className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-purple-600 hover:bg-purple-700 text-white text-xs font-semibold">
              <Search className="w-3.5 h-3.5" /> Run {mode.toUpperCase()}
            </button>
          </form>
        </div>

        <div className="card-surface rounded-xl p-4">
          <div className="text-xs font-semibold mb-2">Memories Retained per Bank</div>
          <div className="h-36">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts?.memory_banks_chart || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                <XAxis dataKey="bank" tick={{ fontSize: 10 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="entries" fill="#a855f7" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {queryResult && (
        <div className="card-surface rounded-xl p-4 space-y-3 border border-purple-500/30 text-xs">
          <div className="flex justify-between font-semibold">
            <span className="text-purple-400">Hindsight {queryResult.operation} Result</span>
            <span className="font-mono text-muted">{queryResult.backend}</span>
          </div>
          {queryResult.reflection && <div className="whitespace-pre-wrap p-3 rounded-lg muted-surface">{queryResult.reflection}</div>}
          {queryResult.conflicts?.length > 0 && (
            <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-400 space-y-1">
              <div className="font-bold flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4" /> Memory Conflict Detected
              </div>
              {queryResult.conflicts.map((c: any, idx: number) => (
                <div key={idx}>{c.detail}</div>
              ))}
            </div>
          )}
          <div className="space-y-2">
            {(queryResult.results || queryResult.memories_used || []).map((m: any) => (
              <div key={m.id} className="p-2.5 rounded-lg muted-surface flex justify-between gap-4">
                <div>
                  <div className="font-mono text-[11px] text-purple-400">{m.bank_id} • {m.source_invoice_id || m.source_contract_ref || 'experience'}</div>
                  <div className="mt-0.5">{m.content}</div>
                </div>
                <span className="font-mono shrink-0">{Math.round((m.relevance_score || 0.9) * 100)}%</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Memory Timeline */}
      <div className="card-surface rounded-xl p-5 space-y-3">
        <h2 className="text-sm font-semibold">Retained Business Memory Timeline</h2>
        <div className="space-y-2.5">
          {(data?.memories || []).map((m: any) => (
            <div key={m.id} className="p-3 rounded-lg muted-surface text-xs space-y-1">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-mono font-semibold text-purple-400">{m.id}</span>
                  <span className="px-2 py-0.5 rounded bg-purple-500/15 text-purple-400 text-[10px] font-semibold">
                    {m.memory_type}
                  </span>
                  <span className="font-mono text-[11px] text-muted">{m.bank_id}</span>
                </div>
                <div className="flex items-center gap-2">
                  {m.verified && (
                    <span className="inline-flex items-center gap-1 text-emerald-500 font-semibold">
                      <CheckCircle2 className="w-3.5 h-3.5" /> Human Verified
                    </span>
                  )}
                  <span className="font-mono text-[10px] text-muted">{m.backend}</span>
                </div>
              </div>
              <div>{m.content}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
