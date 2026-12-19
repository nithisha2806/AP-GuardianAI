import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Brain,
  Captions,
  Download,
  GitCompare,
  Play,
  RefreshCw,
  Scale,
  ShieldAlert,
  Sparkles,
  Square,
  Truck,
  Video,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api, formatINR } from '../api/client';
import { LangGraphFlowDiagram } from '../components/LangGraphFlowDiagram';
import { useDemoPresenter } from '../context/DemoPresenterContext';

const SCENARIOS = [
  {
    key: 'scenario_a',
    invoiceId: 'INV-2026-1001',
    title: 'Scenario A: Handwritten Proof-of-Delivery Intelligence',
    subtitle: '100 laptops billed vs scanned GRN handwritten "12 boxes damaged, 88 accepted"',
    badge: 'VLM + OCR BBox + Partial Pay HITL',
    icon: Truck,
  },
  {
    key: 'scenario_b',
    invoiceId: 'INV-2026-2002',
    title: 'Scenario B: Business Email Compromise (BEC) & Bank Change',
    subtitle: 'Approved vendor-billing.com vs lookalike vendor-billing.co requesting ICICI ****9904',
    badge: 'Domain Forensics + Payment Hold + Voice',
    icon: ShieldAlert,
  },
  {
    key: 'scenario_c',
    invoiceId: 'INV-2026-3003',
    title: 'Scenario C: Contract Pricing Dispute & Hindsight Memory',
    subtitle: 'Contract ₹1,000/unit vs Invoice ₹1,200/unit (₹50,000 discrepancy) + Prior ABC Tech Memory',
    badge: '₹50k HITL + Hindsight + Draft Email',
    icon: Scale,
  },
  {
    key: 'splitting',
    invoiceId: 'INV-2026-4001',
    title: 'Bonus: Invoice Splitting & Shared Bank Shell Graph',
    subtitle: '3 sub-₹1L invoices totaling ₹2,81,500 + Neo4j shared bank/address across Vertex & Orion',
    badge: 'GraphRAG + Splitting Detection',
    icon: Brain,
  },
];

export const JudgeDemoPage: React.FC = () => {
  const presenter = useDemoPresenter();
  const [running, setRunning] = useState<string | null>(null);
  const [result, setResult] = useState<any>(null);
  const [compareResult, setCompareResult] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (presenter.lastResult) setResult(presenter.lastResult);
  }, [presenter.lastResult]);

  useEffect(() => {
    if (presenter.lastCompare) setCompareResult(presenter.lastCompare);
  }, [presenter.lastCompare]);

  const launch = async (scenarioKey: string) => {
    setRunning(scenarioKey);
    setError(null);
    setCompareResult(null);
    try {
      const res = await api.launchScenario(scenarioKey, 'FORENSICS');
      setResult(res);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setRunning(null);
    }
  };

  const runMemoryCompare = async (invoiceId: string) => {
    setRunning(`compare-${invoiceId}`);
    setError(null);
    try {
      const res = await api.compareMemory(invoiceId);
      setCompareResult(res);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setRunning(null);
    }
  };

  const resetAll = async () => {
    setRunning('reset');
    setResult(null);
    setCompareResult(null);
    try {
      await api.resetDemo();
    } finally {
      setRunning(null);
    }
  };

  const compareChartData = compareResult
    ? [
        { mode: 'No Hindsight', risk_score: compareResult.without_hindsight.risk_score, memories_used: 0 },
        { mode: 'With Hindsight', risk_score: compareResult.with_hindsight.risk_score, memories_used: compareResult.delta.memories_recalled },
      ]
    : [];

  return (
    <div className="space-y-6 pb-24">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-blue-600/15 text-blue-500 text-xs font-semibold mb-1">
            <Sparkles className="w-3.5 h-3.5" /> Financial Forensics Mode • Investigate Everything
          </div>
          <h1 className="text-2xl font-bold tracking-tight">Hackathon Judge Demo Mode</h1>
          <p className="text-xs text-muted">
            Run individual scenarios or launch the automated 9-tab Guided Video Tour with live subtitles and optional browser `.webm` recording.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!presenter.active ? (
            <>
              <button
                onClick={() => presenter.startTour(true)}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-rose-600 to-indigo-600 hover:opacity-95 text-white text-xs font-semibold shadow"
              >
                <Video className="w-4 h-4" />
                Auto-Record Full Demo Video (.webm)
              </button>
              <button
                onClick={() => presenter.startTour(false)}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold shadow"
              >
                <Captions className="w-4 h-4" />
                Play Guided Tour (No Recording)
              </button>
            </>
          ) : (
            <button
              onClick={presenter.stopTour}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold"
            >
              <Square className="w-3.5 h-3.5" /> Stop Tour & Save Video
            </button>
          )}

          {presenter.recordedVideoUrl && (
            <a
              href={presenter.recordedVideoUrl}
              download={presenter.recordedFileName}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold shadow"
            >
              <Download className="w-4 h-4" /> Download Recorded Video
            </a>
          )}

          <button
            onClick={() => presenter.setVoiceEnabled((v) => !v)}
            className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl card-surface text-xs font-semibold ${
              presenter.voiceEnabled ? 'text-emerald-500 border-emerald-500/40' : 'text-muted'
            }`}
          >
            {presenter.voiceEnabled ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
            {presenter.voiceEnabled ? 'Female Voiceover On' : 'Voiceover Off'}
          </button>

          {presenter.availableVoices.length > 0 && (
            <select
              value={presenter.selectedVoiceName}
              onChange={(e) => presenter.setSelectedVoiceName(e.target.value)}
              className="px-2.5 py-2 rounded-xl card-surface text-xs max-w-[200px]"
              title="Select narration voice"
            >
              {presenter.availableVoices.map((vn) => (
                <option key={vn} value={vn} className="bg-slate-900 text-white">
                  Voice: {vn}
                </option>
              ))}
            </select>
          )}

          <button
            onClick={resetAll}
            disabled={running !== null}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl card-surface text-xs font-semibold hover:opacity-80"
          >
            <RefreshCw className={`w-4 h-4 ${running === 'reset' ? 'animate-spin' : ''}`} />
            Reset Dataset
          </button>
        </div>
      </div>

      {presenter.ttsStatus && (
        <div className="p-3 rounded-xl bg-blue-500/10 border border-blue-500/30 text-blue-400 text-xs font-medium">
          {presenter.ttsStatus}
        </div>
      )}

      {error && (
        <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-500 text-xs">{error}</div>
      )}

      {/* Scenario Launcher Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {SCENARIOS.map((sc) => {
          const Icon = sc.icon;
          return (
            <div key={sc.key} className="card-surface rounded-xl p-5 flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-500">
                    <Icon className="w-4 h-4" /> {sc.badge}
                  </span>
                  <span className="font-mono text-[11px] text-muted">{sc.invoiceId}</span>
                </div>
                <h3 className="text-base font-bold mt-2">{sc.title}</h3>
                <p className="text-xs text-muted mt-1">{sc.subtitle}</p>
              </div>

              <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
                <button
                  onClick={() => launch(sc.key)}
                  disabled={running !== null}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold disabled:opacity-50"
                >
                  <Play className="w-3.5 h-3.5" />
                  {running === sc.key ? 'Investigating Everything...' : 'Investigate Everything'}
                </button>
                <button
                  onClick={() => runMemoryCompare(sc.invoiceId)}
                  disabled={running !== null}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg muted-surface hover:opacity-80 text-xs font-semibold"
                >
                  <GitCompare className="w-3.5 h-3.5 text-purple-500" />
                  Memory vs No-Memory
                </button>
                <Link to={`/investigate/${sc.invoiceId}`} className="ml-auto text-xs font-semibold text-blue-500 hover:underline">
                  Split-Screen &rarr;
                </Link>
              </div>
            </div>
          );
        })}
      </div>

      {/* Live Investigation Output + Visual LangGraph Flow */}
      {result && (
        <div className="space-y-4">
          <LangGraphFlowDiagram timeline={result.timeline} status={result.status} mode={result.mode} />

          <div className="card-surface rounded-xl p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-bold">
                  Forensic Run {result.id} ({result.invoice_id})
                </h2>
                <p className="text-xs text-muted">
                  Thread: <span className="font-mono">{result.thread_id}</span> • Status:{' '}
                  <span className="font-semibold text-amber-500">{result.status}</span> • Risk: {result.risk_score}/100
                </p>
              </div>
              <div className="flex gap-2">
                <Link to={`/investigate/${result.invoice_id}`} className="px-3 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-semibold">
                  Inspect Split-Screen & BBoxes
                </Link>
                {result.status === 'WAITING_HUMAN' && (
                  <Link to="/approvals" className="px-3 py-1.5 rounded-lg bg-amber-500 text-slate-950 text-xs font-bold">
                    Approve / Reject Interrupt &rarr;
                  </Link>
                )}
              </div>
            </div>

            {result.contradictions?.length > 0 && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {result.contradictions.map((c: any, idx: number) => (
                  <div key={idx} className="p-3 rounded-lg border border-rose-500/30 bg-rose-500/5 text-xs space-y-1">
                    <div className="font-semibold text-rose-400">
                      Contradiction: {c.source_a} &harr; {c.source_b}
                    </div>
                    <div>&bull; {c.claim_a}</div>
                    <div>&bull; {c.claim_b}</div>
                    <div className="font-mono font-bold text-rose-500">Impact: {formatINR(c.financial_impact)}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Memory vs No-Memory Side-by-Side Comparison + Bar Chart */}
      {compareResult && (
        <div className="card-surface rounded-xl p-5 space-y-4 border-2 border-purple-500/40">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold flex items-center gap-2">
              <GitCompare className="w-5 h-5 text-purple-500" />
              Hindsight Memory vs No-Memory Comparison ({compareResult.invoice_id})
            </h2>
            <span className="px-2.5 py-1 rounded-full bg-purple-500/15 text-purple-400 text-xs font-semibold">
              {compareResult.delta.memories_recalled} Real Memories Retrieved
            </span>
          </div>
          <p className="text-xs text-muted">{compareResult.delta.explanation}</p>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <div className="p-4 rounded-xl muted-surface space-y-2 text-xs">
              <div className="font-bold text-slate-400">WITHOUT HINDSIGHT (NO_MEMORY)</div>
              <div>Memory Assisted: <span className="font-mono">false</span></div>
              <div>Risk Score: <span className="font-mono">{compareResult.without_hindsight.risk_score}/100</span></div>
              <div>Summary: {compareResult.without_hindsight.summary}</div>
            </div>

            <div className="p-4 rounded-xl border border-purple-500/30 bg-purple-500/5 space-y-2 text-xs">
              <div className="font-bold text-purple-400">WITH HINDSIGHT MEMORY (RECALL + REFLECT)</div>
              <div>Memory Assisted: <span className="font-mono">{String(compareResult.with_hindsight.memory_assisted)}</span></div>
              <div>Risk Score: <span className="font-mono">{compareResult.with_hindsight.risk_score}/100</span></div>
              <div>
                Recalled Context:{' '}
                {compareResult.with_hindsight.hindsight_events?.[0]?.reflection || 'No prior history'}
              </div>
            </div>

            <div className="p-3 rounded-xl muted-surface h-44">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={compareChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                  <XAxis dataKey="mode" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="risk_score" name="Risk Score" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="memories_used" name="Memories Recalled" fill="#10b981" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
