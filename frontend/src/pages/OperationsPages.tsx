import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Download } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, formatINR } from '../api/client';

export const ExceptionsPage: React.FC = () => {
  const [list, setList] = useState<any[]>([]);
  useEffect(() => {
    api.getExceptions().then(setList);
  }, []);
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold">Exception Management</h1>
      <div className="card-surface rounded-xl p-4 overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left text-muted border-b border-slate-200 dark:border-slate-800">
              <th className="py-2 pr-3">ID</th>
              <th className="py-2 pr-3">Invoice</th>
              <th className="py-2 pr-3">Category</th>
              <th className="py-2 pr-3">Severity</th>
              <th className="py-2 pr-3">Disputed</th>
              <th className="py-2 pr-3">Status</th>
              <th className="py-2 pr-3">Title</th>
            </tr>
          </thead>
          <tbody>
            {list.map((e) => (
              <tr key={e.id} className="border-b border-slate-100 dark:border-slate-800/60">
                <td className="py-2.5 pr-3 font-mono">{e.id}</td>
                <td className="py-2.5 pr-3">
                  <Link to={`/investigate/${e.invoice_id}`} className="text-blue-500 font-semibold hover:underline">
                    {e.invoice_id}
                  </Link>
                </td>
                <td className="py-2.5 pr-3 font-mono">{e.category}</td>
                <td className="py-2.5 pr-3 font-semibold text-amber-500">{e.severity}</td>
                <td className="py-2.5 pr-3 font-mono">{formatINR(e.disputed_amount)}</td>
                <td className="py-2.5 pr-3">{e.status}</td>
                <td className="py-2.5 pr-3">{e.title}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {list.length === 0 && <div className="py-8 text-center text-xs text-muted">No exceptions recorded yet. Run a scenario in Judge Demo Mode.</div>}
      </div>
    </div>
  );
};

export const TimelinePage: React.FC = () => {
  const [runs, setRuns] = useState<any[]>([]);
  useEffect(() => {
    api.getInvestigations().then(setRuns);
  }, []);
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold">Multi-Agent Activity Timeline</h1>
      {runs.map((r) => (
        <div key={r.id} className="card-surface rounded-xl p-5 space-y-3">
          <div className="flex justify-between text-xs font-semibold">
            <span>{r.id} • Invoice {r.invoice_id} ({r.mode})</span>
            <span className="font-mono text-blue-500">{r.status} • {r.duration_ms} ms</span>
          </div>
          <div className="space-y-2">
            {(r.timeline || []).map((t: any, i: number) => (
              <div key={i} className="p-2.5 rounded-lg muted-surface text-xs">
                <span className="font-semibold text-blue-500">{t.agent}:</span> {t.title} — <span className="text-muted">{t.detail}</span>
              </div>
            ))}
          </div>
        </div>
      ))}
      {runs.length === 0 && <div className="card-surface rounded-xl p-8 text-center text-xs text-muted">No investigation timelines recorded yet.</div>}
    </div>
  );
};

export const McpActivityPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  useEffect(() => {
    api.getMcpTraces().then(setData);
  }, []);
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold">MCP Tool Activity (Official Python MCP SDK)</h1>
          <p className="text-xs text-muted">{data?.sdk} • Server: {data?.server_name}</p>
        </div>
        <span className="px-3 py-1 rounded-full muted-surface text-xs font-mono">{data?.total_calls ?? 0} tool calls</span>
      </div>
      <div className="space-y-2.5">
        {(data?.traces || []).map((t: any, idx: number) => (
          <div key={idx} className="card-surface rounded-xl p-4 text-xs space-y-1.5">
            <div className="flex justify-between font-mono font-semibold">
              <span className="text-emerald-500">{t.tool}()</span>
              <span className="text-muted">{t.invoice_id} • {t.latency_ms}ms • {t.transport}</span>
            </div>
            <div className="font-mono text-[11px] text-muted">Arguments: {JSON.stringify(t.arguments)}</div>
            <pre className="p-2 rounded bg-slate-950/70 text-slate-200 overflow-x-auto max-h-36 text-[11px]">
              {JSON.stringify(t.result, null, 2)}
            </pre>
          </div>
        ))}
        {(!data?.traces || data.traces.length === 0) && (
          <div className="card-surface rounded-xl p-8 text-center text-xs text-muted">Run any investigation to inspect live FastMCP ERP tool calls.</div>
        )}
      </div>
    </div>
  );
};

export const VendorsPage: React.FC = () => {
  const [vendors, setVendors] = useState<any[]>([]);
  const [charts, setCharts] = useState<any>(null);
  useEffect(() => {
    api.getVendors().then(setVendors);
    api.getAnalyticsCharts().then(setCharts);
  }, []);
  return (
    <div className="space-y-5">
      <h1 className="text-xl font-bold">Vendor Intelligence & Risk Matrix</h1>

      <div className="card-surface rounded-xl p-5">
        <h2 className="text-sm font-semibold mb-3">YTD Vendor Spend vs Disputed Exposure (₹ Lakhs)</h2>
        <div className="h-56">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={charts?.vendor_exposure || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar dataKey="spend_lakhs" name="YTD Spend (₹L)" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              <Bar dataKey="disputed_lakhs" name="Disputed (₹L)" fill="#ef4444" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {vendors.map((v) => (
          <div key={v.id} className="card-surface rounded-xl p-5 text-xs space-y-2">
            <div className="flex justify-between items-center">
              <div className="text-sm font-bold">{v.name}</div>
              <span className="px-2 py-0.5 rounded-full bg-blue-500/15 text-blue-400 font-semibold">{v.risk_tier} RISK</span>
            </div>
            <div className="font-mono text-muted">{v.id} • Domain: {v.approved_domain} • Tax ID: {v.tax_id}</div>
            <div>Bank: <strong>{v.bank_name}</strong> {v.bank_account_masked} ({v.ifsc_code})</div>
            <div>Trusted Contact: {v.trusted_contact_name} ({v.trusted_contact_role}) • {v.trusted_contact_phone_masked}</div>
            <div className="text-muted">Address: {v.address}</div>
            <div className="flex justify-between pt-2 border-t border-slate-200 dark:border-slate-800">
              <span>YTD Spend: <strong>{formatINR(v.total_spend_ytd)}</strong></span>
              <span>Recurring Issues: <strong>{v.recurring_exception_count}</strong></span>
            </div>
            {v.changes?.length > 0 && (
              <div className="p-2 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-400">
                Change Alert: {v.changes[0].old} &rarr; {v.changes[0].new} ({v.changes[0].status})
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

export const ContractsPage: React.FC = () => {
  const [contracts, setContracts] = useState<any[]>([]);
  useEffect(() => {
    api.getContracts().then(setContracts);
  }, []);
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold">Contract Intelligence</h1>
      <div className="space-y-3">
        {contracts.map((c) => (
          <div key={c.id} className="card-surface rounded-xl p-5 text-xs space-y-2">
            <div className="flex justify-between font-bold text-sm">
              <span>{c.contract_number} — {c.title}</span>
              <span className="text-emerald-500">{c.status}</span>
            </div>
            <div className="text-muted">
              Valid: {c.effective_date} to {c.expiry_date} • Terms: {c.payment_terms} • Early Pay Discount: {c.early_payment_discount_pct}% (&le;{c.early_payment_days}d)
            </div>
            <div><strong>Acceptance Policy:</strong> {c.acceptance_policy}</div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2 pt-1">
              {(c.pricing_clauses || []).map((cl: any, idx: number) => (
                <div key={idx} className="p-2.5 rounded-lg muted-surface font-mono">
                  Clause {cl.clause}: {cl.sku} ({cl.description}) = {formatINR(cl.unit_price)}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

export const PaymentsPage: React.FC = () => {
  const [payments, setPayments] = useState<any[]>([]);
  useEffect(() => {
    api.getPayments().then(setPayments);
  }, []);
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold">Payment Journey Tracker</h1>
        <p className="text-xs text-muted">Mandatory safety: AP Guardian AI never transfers funds or releases payments autonomously.</p>
      </div>
      <div className="card-surface rounded-xl p-4 overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left text-muted border-b border-slate-200 dark:border-slate-800">
              <th className="py-2 pr-3">Invoice</th>
              <th className="py-2 pr-3">Vendor</th>
              <th className="py-2 pr-3">Amount</th>
              <th className="py-2 pr-3">Due Date</th>
              <th className="py-2 pr-3">Invoice Status</th>
              <th className="py-2 pr-3">Payment Status</th>
              <th className="py-2 pr-3">Reference</th>
            </tr>
          </thead>
          <tbody>
            {payments.map((p) => (
              <tr key={p.invoice_id} className="border-b border-slate-100 dark:border-slate-800/60">
                <td className="py-2.5 pr-3 font-semibold text-blue-500">
                  <Link to={`/investigate/${p.invoice_id}`}>{p.invoice_number}</Link>
                </td>
                <td className="py-2.5 pr-3 font-mono">{p.vendor_id}</td>
                <td className="py-2.5 pr-3 font-mono">{formatINR(p.total_amount)}</td>
                <td className="py-2.5 pr-3">{p.due_date}</td>
                <td className="py-2.5 pr-3">{p.invoice_status}</td>
                <td className="py-2.5 pr-3 font-semibold">{p.payment_status}</td>
                <td className="py-2.5 pr-3 font-mono">{p.payment_reference || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export const ForensicsPage: React.FC = () => {
  const [runs, setRuns] = useState<any[]>([]);
  const [audits, setAudits] = useState<any[]>([]);
  useEffect(() => {
    api.getInvestigations().then(setRuns);
    api.getAuditEvents().then(setAudits);
  }, []);

  const downloadDossier = async (runId: string) => {
    const dossier = await api.getForensicDossier(runId);
    const blob = new Blob([JSON.stringify(dossier, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `forensic-dossier-${runId}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5">
      <h1 className="text-xl font-bold">Forensic Evidence Chains & Immutable Audit Log</h1>
      {runs.map((r) => (
        <div key={r.id} className="card-surface rounded-xl p-5 space-y-3 text-xs">
          <div className="flex items-center justify-between">
            <div className="font-bold text-sm">{r.id} — Invoice {r.invoice_id}</div>
            <button
              onClick={() => downloadDossier(r.id)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg muted-surface hover:opacity-80 font-semibold"
            >
              <Download className="w-3.5 h-3.5" /> Download Dossier JSON
            </button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-2">
            {(r.forensic_chain || []).map((st: any, idx: number) => (
              <div key={idx} className="p-2.5 rounded-lg muted-surface">
                <div className="font-semibold text-blue-500">{st.stage}</div>
                <div className="text-muted mt-0.5">{st.detail}</div>
              </div>
            ))}
          </div>
        </div>
      ))}

      <div className="card-surface rounded-xl p-5 space-y-2">
        <h2 className="text-sm font-semibold">Append-Only Audit Trail ({audits.length} events)</h2>
        <div className="max-h-96 overflow-y-auto space-y-1.5 text-xs">
          {audits.map((a) => (
            <div key={a.id} className="p-2.5 rounded-lg muted-surface flex flex-wrap justify-between gap-2 font-mono">
              <span>{a.action} ({a.entity_type}:{a.entity_id})</span>
              <span className="text-muted">{a.actor} [{a.actor_role}]</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export const AnalyticsPage: React.FC = () => {
  const [evalData, setEvalData] = useState<any>(null);
  const [charts, setCharts] = useState<any>(null);
  useEffect(() => {
    api.getEvaluation().then(setEvalData);
    api.getAnalyticsCharts().then(setCharts);
  }, []);

  const chartRows = evalData
    ? [
        { metric: 'Extraction Acc %', value: evalData.extraction_accuracy_pct ?? 0 },
        { metric: 'Precision %', value: evalData.exception_precision_pct ?? 0 },
        { metric: 'Recall %', value: evalData.exception_recall_pct ?? 0 },
        { metric: 'Override Rate %', value: evalData.human_override_rate_pct ?? 0 },
      ]
    : [];

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold">Analytics, Benford Forensics & Evaluation</h1>
        <p className="text-xs text-muted">{evalData?.note}</p>
      </div>
      {evalData && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
            <div className="card-surface rounded-xl p-4">
              <div className="text-muted">Extraction Accuracy</div>
              <div className="text-xl font-bold font-mono mt-1">{evalData.extraction_accuracy_pct ?? 'N/A'}%</div>
            </div>
            <div className="card-surface rounded-xl p-4">
              <div className="text-muted">Avg Field Confidence</div>
              <div className="text-xl font-bold font-mono mt-1">{Math.round((evalData.avg_field_confidence || 0) * 100)}%</div>
            </div>
            <div className="card-surface rounded-xl p-4">
              <div className="text-muted">Exception Precision / Recall</div>
              <div className="text-xl font-bold font-mono mt-1">
                {evalData.exception_precision_pct ?? 'N/A'}% / {evalData.exception_recall_pct ?? 'N/A'}%
              </div>
            </div>
            <div className="card-surface rounded-xl p-4">
              <div className="text-muted">Memory Bank Entries</div>
              <div className="text-xl font-bold font-mono mt-1">{evalData.memory_bank_entries}</div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="card-surface rounded-xl p-5">
              <h2 className="text-sm font-semibold mb-3">Benford's Law First-Digit Anomaly Check (%)</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={charts?.benford_distribution || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                    <XAxis dataKey="digit" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="observed_pct" name="Observed Invoice %" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                    <Line type="monotone" dataKey="expected_pct" name="Benford Expected %" stroke="#f59e0b" strokeWidth={2.5} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card-surface rounded-xl p-5">
              <h2 className="text-sm font-semibold mb-3">Risk Score Histogram Across Runs</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={charts?.risk_histogram || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                    <XAxis dataKey="range" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Investigations" fill="#ef4444" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card-surface rounded-xl p-5">
              <h2 className="text-sm font-semibold mb-3">Measured Extraction & Exception Evaluation</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartRows}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                    <XAxis dataKey="metric" tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="value" fill="#6366f1" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card-surface rounded-xl p-5">
              <h2 className="text-sm font-semibold mb-3">No-Memory vs Hindsight-Assisted Runs</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={charts?.memory_impact || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                    <XAxis dataKey="cohort" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="runs" name="Run Count" fill="#a855f7" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="avg_risk" name="Avg Risk Score" fill="#10b981" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
};

export const PoliciesPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [name, setName] = useState('FY2026 Q4 Strict Audit Policy');
  const [tol, setTol] = useState('0.25');

  const load = () => api.getPolicies().then(setData);
  useEffect(() => {
    load();
  }, []);

  const publishPolicy = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.createPolicy({
      name,
      auto_approve_limit: '100000.00',
      manager_approval_limit: '500000.00',
      cfo_approval_limit: '1500000.00',
      discrepancy_escalation_threshold: '50000.00',
      price_variance_tolerance_pct: tol,
      qty_variance_tolerance_pct: '0.00',
      require_voice_for_bank_change: true,
      notes: 'Published from Policy Management UI',
      updated_by: 'Vikram Mehta (CFO)',
    });
    load();
  };

  return (
    <div className="space-y-5">
      <h1 className="text-xl font-bold">Versioned Policy Management & Policy Drift Detector</h1>

      {data?.policy_drift_alerts?.length > 0 && (
        <div className="card-surface rounded-xl p-4 border border-amber-500/40 bg-amber-500/5 space-y-2 text-xs">
          <div className="font-bold text-amber-500">Policy Drift Alerts ({data.policy_drift_alerts.length} open invoices impacted)</div>
          {data.policy_drift_alerts.map((al: any) => (
            <div key={al.invoice_id}>
              <strong>{al.invoice_number}:</strong> {al.reason}
            </div>
          ))}
        </div>
      )}

      <form onSubmit={publishPolicy} className="card-surface rounded-xl p-4 flex flex-wrap gap-2 items-center text-xs">
        <input value={name} onChange={(e) => setName(e.target.value)} className="flex-1 min-w-[200px] px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
        <input value={tol} onChange={(e) => setTol(e.target.value)} className="w-28 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" placeholder="Tol %" />
        <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold">Publish New Policy Version</button>
      </form>

      <div className="space-y-3">
        {(data?.policies || []).map((p: any) => (
          <div key={p.id} className="card-surface rounded-xl p-4 text-xs space-y-1">
            <div className="flex justify-between font-bold">
              <span>v{p.version} — {p.name}</span>
              <span className={p.active ? 'text-emerald-500' : 'text-muted'}>{p.active ? 'ACTIVE' : 'SUPERSEDED'}</span>
            </div>
            <div className="font-mono text-muted">
              Auto-Approve &lt; {formatINR(p.auto_approve_limit)} | Escalate &ge; {formatINR(p.discrepancy_escalation_threshold)} | Price Tol: {p.price_variance_tolerance_pct}%
            </div>
            <div>{p.notes}</div>
          </div>
        ))}
      </div>
    </div>
  );
};

export const SettingsPage: React.FC = () => {
  const [status, setStatus] = useState<any>(null);
  useEffect(() => {
    api.getIntegrations().then(setStatus);
  }, []);
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold">Settings & Live Integration Diagnostics</h1>
        <p className="text-xs text-muted">Honest runtime status of every external SDK and local/demo adapter configured via .env.</p>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {status &&
          Object.entries(status).map(([key, val]: [string, any]) => (
            <div key={key} className="card-surface rounded-xl p-4 text-xs space-y-1.5">
              <div className="flex justify-between items-center font-bold uppercase">
                <span>{key}</span>
                <span className={`px-2 py-0.5 rounded-full text-[10px] ${
                  val.connected_live ? 'bg-emerald-500/20 text-emerald-500' : 'bg-amber-500/20 text-amber-500'
                }`}>
                  {val.connected_live ? 'LIVE CONNECTED' : 'LOCAL / DEMO ADAPTER'}
                </span>
              </div>
              <div className="font-mono text-blue-500">{val.mode || val.provider}</div>
              <div className="text-muted">{val.note}</div>
            </div>
          ))}
      </div>
    </div>
  );
};
