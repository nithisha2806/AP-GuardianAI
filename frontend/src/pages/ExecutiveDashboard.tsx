import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  Brain,
  CheckCircle2,
  Clock,
  DollarSign,
  FileCheck2,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, formatINR } from '../api/client';

const SEV_COLORS: Record<string, string> = {
  CRITICAL: '#ef4444',
  HIGH: '#f59e0b',
  MEDIUM: '#3b82f6',
  LOW: '#10b981',
};

export const ExecutiveDashboard: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [charts, setCharts] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.getDashboard(), api.getAnalyticsCharts()])
      .then(([dash, ch]) => {
        setData(dash);
        setCharts(ch);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading && !data) return <div className="p-8 text-sm text-muted">Loading executive metrics...</div>;
  const m = data?.metrics || {};

  const primaryKpis = [
    { label: 'Total Invoice Value', value: formatINR(m.total_invoice_value), sub: `${m.invoices_processed ?? 0} invoices`, icon: DollarSign, color: 'text-emerald-500' },
    { label: 'Amount on Hold', value: formatINR(m.amount_on_hold), sub: `${m.pending_approvals ?? 0} pending HITL`, icon: Clock, color: 'text-amber-500' },
    { label: 'Exceptions Detected', value: m.exceptions_detected ?? 0, sub: `${m.high_risk_cases ?? 0} high-risk`, icon: ShieldAlert, color: 'text-rose-500' },
    { label: 'Memory-Assisted Runs', value: m.memory_assisted_investigations ?? 0, sub: `${m.avg_investigation_time_ms ?? 0} ms avg`, icon: Brain, color: 'text-purple-500' },
    { label: 'Verified Resolution Rate', value: `${m.verified_resolution_rate_pct ?? 0}%`, sub: `${m.human_correction_rate_pct ?? 0}% field edits`, icon: CheckCircle2, color: 'text-blue-500' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Executive AP Risk & Forensics Command</h1>
          <p className="text-xs text-muted mt-0.5">
            Real-time financial exposure, multi-agent telemetry, Hindsight learning, and payment protection.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/demo"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold shadow"
          >
            <Sparkles className="w-4 h-4" />
            Judge Demo Mode
          </Link>
          <Link
            to="/investigate"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl card-surface text-xs font-semibold hover:opacity-90"
          >
            Split-Screen Workspace <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </div>

      {/* 5 Clean Primary KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3.5">
        {primaryKpis.map((k) => {
          const Icon = k.icon;
          return (
            <div key={k.label} className="card-surface rounded-xl p-4 flex flex-col justify-between gap-2">
              <div className="flex items-center justify-between">
                <span className="text-xs text-muted">{k.label}</span>
                <Icon className={`w-4 h-4 ${k.color}`} />
              </div>
              <div className="text-xl font-bold font-mono">{k.value}</div>
              <div className="text-[11px] text-muted">{k.sub}</div>
            </div>
          );
        })}
      </div>

      {/* Secondary Compact Strip */}
      <div className="card-surface rounded-xl px-4 py-2.5 flex flex-wrap items-center justify-between gap-4 text-xs">
        <span className="flex items-center gap-1.5"><AlertTriangle className="w-3.5 h-3.5 text-rose-500" /> Duplicate Warnings: <strong className="font-mono">{m.duplicate_invoice_warnings ?? 0}</strong></span>
        <span className="flex items-center gap-1.5"><DollarSign className="w-3.5 h-3.5 text-rose-500" /> Duplicate Exposure: <strong className="font-mono">{formatINR(m.potential_duplicate_exposure)}</strong></span>
        <span className="flex items-center gap-1.5"><FileCheck2 className="w-3.5 h-3.5 text-indigo-500" /> Repeated Vendor Issues: <strong className="font-mono">{m.repeated_vendor_issues ?? 0}</strong></span>
        <span className="flex items-center gap-1.5"><Clock className="w-3.5 h-3.5 text-amber-500" /> Due &le;10d: <strong className="font-mono">{data?.impact_forecast?.urgent_invoices_due_within_10d ?? 0}</strong></span>
      </div>

      {/* Row 1 of Graphs: Vendor Spend vs Disputed + Payment Aging */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="card-surface rounded-xl p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold">Vendor Spend vs Disputed Exposure (₹ Lakhs)</h2>
            <Link to="/vendors" className="text-xs text-blue-500 hover:underline">Vendors &rarr;</Link>
          </div>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts?.vendor_exposure || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="spend_lakhs" name="YTD Spend (₹L)" fill="#3b82f6" radius={[5, 5, 0, 0]} />
                <Bar dataKey="disputed_lakhs" name="Disputed (₹L)" fill="#ef4444" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-surface rounded-xl p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold">Invoice Maturity & Payment Hold Forecast (₹ Lakhs)</h2>
            <Link to="/payments" className="text-xs text-blue-500 hover:underline">Payments &rarr;</Link>
          </div>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={charts?.invoice_aging || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                <XAxis dataKey="bucket" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Area type="monotone" dataKey="on_hold" name="On Hold / Disputed (₹L)" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.25} />
                <Area type="monotone" dataKey="scheduled_or_open" name="Scheduled / Open (₹L)" stroke="#10b981" fill="#10b981" fillOpacity={0.2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Row 2 of Graphs: Root Cause + Severity Donut + Early Pay */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="card-surface rounded-xl p-5">
          <h2 className="text-sm font-semibold mb-3">Root Cause Exposure (INR)</h2>
          {data?.root_cause_breakdown?.length ? (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.root_cause_breakdown} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                  <XAxis type="number" tick={{ fontSize: 10 }} />
                  <YAxis dataKey="category" type="category" width={120} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="exposure" fill="#6366f1" radius={[0, 5, 5, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-56 flex items-center justify-center text-xs text-muted text-center">
              Run a Judge Demo scenario to populate exception exposure.
            </div>
          )}
        </div>

        <div className="card-surface rounded-xl p-5">
          <h2 className="text-sm font-semibold mb-3">Exception Severity Distribution</h2>
          {charts?.severity_distribution?.length ? (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={charts.severity_distribution}
                    dataKey="count"
                    nameKey="severity"
                    innerRadius={45}
                    outerRadius={75}
                    paddingAngle={4}
                  >
                    {charts.severity_distribution.map((entry: any) => (
                      <Cell key={entry.severity} fill={SEV_COLORS[entry.severity] || '#64748b'} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-56 flex items-center justify-center text-xs text-muted text-center">
              No active exceptions yet.
            </div>
          )}
        </div>

        <div className="card-surface rounded-xl p-5 space-y-3">
          <h2 className="text-sm font-semibold">Smart Early-Payment Savings</h2>
          {(data?.early_payment_opportunities || []).map((opp: any) => (
            <div key={opp.invoice_id} className="p-3 rounded-xl border border-emerald-500/25 bg-emerald-500/5 text-xs">
              <div className="flex justify-between font-semibold">
                <Link to={`/investigate/${opp.invoice_id}`} className="text-blue-500 hover:underline">
                  {opp.invoice_number}
                </Link>
                <span className="text-emerald-500 font-mono">Save {formatINR(opp.potential_savings)}</span>
              </div>
              <div className="text-muted mt-1">
                {opp.discount_pct}% discount within {opp.early_days} days (requires human approval).
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Recent Investigations */}
      <div className="card-surface rounded-xl p-5">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-sm font-semibold">Recent Autonomous Investigations</h2>
          <Link to="/investigate" className="text-xs text-blue-500 hover:underline">
            Open Workspace &rarr;
          </Link>
        </div>
        {data?.recent_runs?.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-muted border-b border-slate-200 dark:border-slate-800">
                  <th className="py-2 pr-3">Run ID</th>
                  <th className="py-2 pr-3">Invoice</th>
                  <th className="py-2 pr-3">Mode</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Risk</th>
                  <th className="py-2 pr-3">Memory</th>
                  <th className="py-2 pr-3">Summary</th>
                </tr>
              </thead>
              <tbody>
                {data.recent_runs.map((r: any) => (
                  <tr key={r.id} className="border-b border-slate-100 dark:border-slate-800/60">
                    <td className="py-2.5 pr-3 font-mono">{r.id}</td>
                    <td className="py-2.5 pr-3 font-semibold">
                      <Link to={`/investigate/${r.invoice_id}`} className="text-blue-500 hover:underline">
                        {r.invoice_id}
                      </Link>
                    </td>
                    <td className="py-2.5 pr-3">{r.mode}</td>
                    <td className="py-2.5 pr-3">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                        r.status === 'WAITING_HUMAN' ? 'bg-amber-500/20 text-amber-500' : 'bg-emerald-500/20 text-emerald-500'
                      }`}>
                        {r.status}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 font-mono">{r.risk_score}/100</td>
                    <td className="py-2.5 pr-3">{r.memory_assisted ? 'Hindsight Active' : 'Baseline'}</td>
                    <td className="py-2.5 pr-3 max-w-md truncate">{r.summary}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="text-xs text-muted py-6 text-center">
            No investigations executed yet. Open Judge Demo Mode to run Signature Scenarios A, B, or C!
          </div>
        )}
      </div>
    </div>
  );
};
