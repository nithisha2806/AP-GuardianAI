import React, { useEffect, useState } from 'react';
import { GitBranch, Search } from 'lucide-react';
import { api } from '../api/client';
import { KnowledgeGraphCanvas } from '../components/KnowledgeGraphCanvas';
import { useDemoPresenter } from '../context/DemoPresenterContext';

export const GraphPage: React.FC = () => {
  const presenter = useDemoPresenter();
  const [graph, setGraph] = useState<any>(null);
  const [question, setQuestion] = useState('shared bank account and suspicious vendor changes');
  const [ragRes, setRagRes] = useState<any>(null);

  useEffect(() => {
    api.getGraph().then(setGraph);
  }, []);

  // Auto-run GraphRAG query during Guided Video Tour
  useEffect(() => {
    if (!presenter.active) return;
    if (presenter.steps[presenter.stepIdx]?.id === 'graph-splitting' && presenter.stepElapsedSec === 2) {
      api.queryGraph({ question }).then(setRagRes).catch(() => {});
    }
  }, [presenter.active, presenter.stepIdx, presenter.stepElapsedSec]);

  const runRag = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await api.queryGraph({ question });
    setRagRes(res);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <GitBranch className="w-5 h-5 text-blue-500" /> Financial Relationship Graph & GraphRAG
          </h1>
          <p className="text-xs text-muted">
            Entity-relationship forensics across Vendors, Invoices, POs, GRNs, Contracts, Bank Accounts, and Approved Contacts.
          </p>
        </div>
        {graph && (
          <span className="px-3 py-1 rounded-full muted-surface text-xs font-mono font-semibold">
            {graph.backend} • {graph.node_count} nodes • {graph.edge_count} edges
          </span>
        )}
      </div>

      <form onSubmit={runRag} className="card-surface rounded-xl p-3 flex gap-2">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          className="flex-1 px-3 py-2 rounded-lg text-xs border border-slate-300 dark:border-slate-700 bg-transparent"
          placeholder="Ask GraphRAG about entity paths or anomalies..."
        />
        <button type="submit" className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 text-white text-xs font-semibold">
          <Search className="w-3.5 h-3.5" /> Query GraphRAG
        </button>
      </form>

      {ragRes && (
        <div className="card-surface rounded-xl p-4 text-xs space-y-2">
          <div className="font-semibold text-blue-500">GraphRAG Paths ({ragRes.graph_paths?.length || 0})</div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-1.5 font-mono text-[11px]">
            {(ragRes.graph_paths || []).map((p: string, i: number) => (
              <div key={i} className="p-2 rounded muted-surface">{p}</div>
            ))}
          </div>
        </div>
      )}

      {graph && (
        <div className="card-surface rounded-xl p-5">
          <KnowledgeGraphCanvas nodes={graph.nodes || []} edges={graph.edges || []} />
        </div>
      )}

      {/* Relationship Anomaly Alerts */}
      <div className="card-surface rounded-xl p-5 space-y-3">
        <h2 className="text-sm font-semibold">Relationship Anomalies Requiring Investigation</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {(graph?.anomalies || []).map((a: any, i: number) => (
            <div key={i} className="p-4 rounded-xl border border-amber-500/30 bg-amber-500/5 text-xs space-y-1.5">
              <div className="flex justify-between font-bold">
                <span className="text-amber-500">{a.anomaly_type}</span>
                <span className="font-mono">{Math.round(a.confidence * 100)}% conf</span>
              </div>
              <div>{a.reason}</div>
              <div className="font-mono text-[11px] text-muted">
                Entities: {a.connected_entities?.map((e: any) => e.name).join(' ↔ ')}
              </div>
              <div className="text-[11px] text-muted">Records: {a.supporting_records?.join(', ')}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
