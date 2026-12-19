import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  Download,
  GitBranch,
  Play,
  ShieldAlert,
  Sparkles,
  Terminal,
} from 'lucide-react';
import { api, formatINR } from '../api/client';
import { DocumentBBoxViewer, type ExtractedFieldItem } from '../components/DocumentBBoxViewer';
import { LangGraphFlowDiagram } from '../components/LangGraphFlowDiagram';
import { useDemoPresenter } from '../context/DemoPresenterContext';

export const InvestigationWorkspace: React.FC = () => {
  const { invoiceId } = useParams();
  const navigate = useNavigate();
  const presenter = useDemoPresenter();
  const [invoices, setInvoices] = useState<any[]>([]);
  const [detail, setDetail] = useState<any>(null);
  const [activeDocIdx, setActiveDocIdx] = useState(0);
  const [selectedField, setSelectedField] = useState<ExtractedFieldItem | null>(null);
  const [activeTab, setActiveTab] = useState<'forensics' | 'timeline' | 'mcp' | 'memory' | 'graph'>('forensics');
  const [running, setRunning] = useState(false);
  const [decisionComment, setDecisionComment] = useState('');
  const [reviewerRole, setReviewerRole] = useState('AP_MANAGER');
  const [toast, setToast] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null);

  useEffect(() => {
    api.getInvoices().then((list) => {
      setInvoices(list);
      if (!invoiceId && list.length > 0) {
        navigate(`/investigate/${list[0].id}`, { replace: true });
      }
    });
  }, [invoiceId, navigate]);

  const loadDetail = (id: string) => {
    api.getInvoiceDetail(id).then((d) => {
      setDetail(d);
      setActiveDocIdx(0);
      setSelectedField(null);
    });
  };

  useEffect(() => {
    if (invoiceId) loadDetail(invoiceId);
  }, [invoiceId]);

  // Auto-click GRN/Contract docs, bounding boxes, Timeline tab & MCP tab during Guided Video Tour
  useEffect(() => {
    if (!presenter.active || !detail) return;
    const stepId = presenter.steps[presenter.stepIdx]?.id;
    const el = presenter.stepElapsedSec;

    if (stepId === 'scen-a-resolve') {
      if (el === 2) {
        const grnIdx = (detail.documents || []).findIndex((d: any) => d.doc_type === 'GRN');
        if (grnIdx >= 0) {
          setActiveDocIdx(grnIdx);
          const hw = (detail.documents[grnIdx].fields || []).find((f: any) =>
            f.field_name.includes('handwritten') || f.field_name.includes('damaged')
          );
          if (hw) setSelectedField(hw);
        }
      } else if (el === 11) {
        setActiveTab('timeline');
      } else if (el === 19) {
        setActiveTab('mcp');
      }
    } else if (stepId === 'scen-c-split') {
      if (el === 2) {
        const cntIdx = (detail.documents || []).findIndex((d: any) => d.doc_type === 'CONTRACT');
        if (cntIdx >= 0) {
          setActiveDocIdx(cntIdx);
          const cl = (detail.documents[cntIdx].fields || []).find((f: any) =>
            f.field_name.includes('contract') || f.field_name.includes('unit_price')
          );
          if (cl) setSelectedField(cl);
        }
      } else if (el === 10) {
        setActiveTab('memory');
      } else if (el === 17) {
        setActiveTab('forensics');
      }
    }
  }, [presenter.active, presenter.stepIdx, presenter.stepElapsedSec, detail]);

  const showToast = (type: 'ok' | 'err', msg: string) => {
    setToast({ type, msg });
    setTimeout(() => setToast(null), 4500);
  };

  const runForensics = async (mode: 'STANDARD' | 'FORENSICS') => {
    if (!invoiceId) return;
    setRunning(true);
    try {
      const res = await api.investigateInvoice(invoiceId, { mode, actor: 'Priya Sharma', actor_role: reviewerRole });
      showToast('ok', `Investigation ${res.id} completed (${res.status})`);
      loadDetail(invoiceId);
    } catch (e: any) {
      showToast('err', e.message);
    } finally {
      setRunning(false);
    }
  };

  const handleDecision = async (decision: string) => {
    const latest = detail?.investigations?.[0];
    if (!latest?.thread_id) return;
    setRunning(true);
    try {
      const res = await api.decideApproval(latest.thread_id, {
        decision,
        reviewer: reviewerRole === 'CFO' ? 'Vikram Mehta' : 'Priya Sharma',
        reviewer_role: reviewerRole,
        comment: decisionComment || `Decision ${decision} from Split-Screen Workspace`,
      });
      setDecisionComment('');
      showToast('ok', `Workflow resumed from checkpoint (${res.status}) and retained in Hindsight.`);
      loadDetail(invoiceId!);
    } catch (e: any) {
      showToast('err', e.message);
    } finally {
      setRunning(false);
    }
  };

  const downloadDossier = async (runId: string) => {
    const dossier = await api.getForensicDossier(runId);
    const blob = new Blob([JSON.stringify(dossier, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `forensic-dossier-${runId}.json`;
    a.click();
    URL.revokeObjectURL(url);
    showToast('ok', `Downloaded audit-ready Forensic Dossier (${runId})`);
  };

  const latestRun = detail?.investigations?.[0];
  const docs = detail?.documents || [];
  const activeDoc = docs[activeDocIdx];

  return (
    <div className="space-y-4">
      {toast && (
        <div
          className={`px-4 py-2.5 rounded-xl text-xs font-semibold border ${
            toast.type === 'ok'
              ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-400'
              : 'bg-rose-500/15 border-rose-500/40 text-rose-400'
          }`}
        >
          {toast.msg}
        </div>
      )}

      {/* Header Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 card-surface rounded-xl p-3.5">
        <div className="flex items-center gap-3">
          <select
            value={invoiceId || ''}
            onChange={(e) => navigate(`/investigate/${e.target.value}`)}
            className="px-3 py-2 rounded-lg text-xs font-semibold border border-slate-300 dark:border-slate-700 bg-transparent"
          >
            {invoices.map((inv) => (
              <option key={inv.id} value={inv.id} className="bg-slate-900 text-white">
                {inv.invoice_number} — {inv.vendor_name} ({formatINR(inv.total_amount)})
              </option>
            ))}
          </select>

          {detail?.invoice && (
            <span className={`px-2.5 py-1 rounded-full text-xs font-semibold ${
              detail.invoice.status === 'WAITING_APPROVAL'
                ? 'bg-amber-500/20 text-amber-500'
                : detail.invoice.status === 'APPROVED'
                ? 'bg-emerald-500/20 text-emerald-500'
                : 'bg-blue-500/20 text-blue-500'
            }`}>
              {detail.invoice.status} • {detail.invoice.payment_status}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {latestRun && (
            <button
              onClick={() => downloadDossier(latestRun.id)}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg muted-surface text-xs font-semibold hover:opacity-80"
            >
              <Download className="w-3.5 h-3.5" /> Export Forensic Dossier
            </button>
          )}
          <button
            onClick={() => runForensics('STANDARD')}
            disabled={running}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg muted-surface text-xs font-semibold hover:opacity-80"
          >
            <Play className="w-3.5 h-3.5" /> Standard Audit
          </button>
          <button
            onClick={() => runForensics('FORENSICS')}
            disabled={running}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold shadow"
          >
            <Sparkles className="w-3.5 h-3.5" /> {running ? 'Investigating...' : 'Investigate Everything'}
          </button>
        </div>
      </div>

      {/* Live LangGraph Execution Flow */}
      {latestRun && <LangGraphFlowDiagram timeline={latestRun.timeline} status={latestRun.status} mode={latestRun.mode} />}

      {/* Split-Screen Layout */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 min-h-[700px]">
        <div className="xl:col-span-6 flex flex-col gap-3">
          {docs.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {docs.map((d: any, idx: number) => (
                <button
                  key={d.id}
                  onClick={() => {
                    setActiveDocIdx(idx);
                    setSelectedField(null);
                  }}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
                    activeDocIdx === idx ? 'bg-blue-600 text-white border-blue-600' : 'card-surface hover:opacity-80'
                  }`}
                >
                  {d.doc_type}: {d.id}
                </button>
              ))}
            </div>
          )}

          {activeDoc ? (
            <div className="flex-1 min-h-[640px]">
              <DocumentBBoxViewer
                document={activeDoc}
                selectedFieldId={selectedField?.id}
                onSelectField={setSelectedField}
                onFieldCorrected={() => invoiceId && loadDetail(invoiceId)}
              />
            </div>
          ) : (
            <div className="card-surface rounded-xl p-8 text-center text-sm text-muted">
              No source documents attached to this invoice.
            </div>
          )}
        </div>

        <div className="xl:col-span-6 flex flex-col gap-4">
          {selectedField && (
            <div className="p-3.5 rounded-xl border border-amber-500/40 bg-amber-500/10 text-xs space-y-1">
              <div className="flex justify-between font-semibold">
                <span>Selected Evidence: {selectedField.field_name} (Page {selectedField.page_number})</span>
                <span className="font-mono">{Math.round(selectedField.confidence * 100)}% conf</span>
              </div>
              <div>Extracted Value: <span className="font-mono font-bold">{selectedField.field_value}</span></div>
              <div className="text-muted">Method: {selectedField.extraction_method} • Status: {selectedField.location_status}</div>
            </div>
          )}

          <div className="card-surface rounded-xl p-4 flex-1 flex flex-col gap-4">
            <div className="flex flex-wrap gap-1.5 border-b border-slate-200 dark:border-slate-800 pb-3">
              {[
                { id: 'forensics', label: 'Forensics & Proposal', icon: ShieldAlert },
                { id: 'timeline', label: 'Agent Timeline', icon: CheckCircle2 },
                { id: 'mcp', label: `MCP Calls (${latestRun?.mcp_trace?.length || 0})`, icon: Terminal },
                { id: 'memory', label: 'Hindsight Memory', icon: Brain },
                { id: 'graph', label: 'Neo4j Graph', icon: GitBranch },
              ].map((tb) => {
                const Icon = tb.icon;
                return (
                  <button
                    key={tb.id}
                    onClick={() => setActiveTab(tb.id as any)}
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold ${
                      activeTab === tb.id ? 'bg-blue-600 text-white' : 'muted-surface hover:opacity-80'
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" /> {tb.label}
                  </button>
                );
              })}
            </div>

            {!latestRun ? (
              <div className="flex-1 flex flex-col items-center justify-center text-center p-8 space-y-3">
                <Sparkles className="w-8 h-8 text-blue-500" />
                <div className="text-sm font-semibold">Ready for Autonomous Investigation</div>
                <p className="text-xs text-muted max-w-md">
                  Click <strong>Investigate Everything</strong> above to parse documents, query ERP via FastMCP, check Hindsight Memory, traverse Neo4j relationships, and surface contradictions.
                </p>
              </div>
            ) : (
              <div className="space-y-4 overflow-y-auto max-h-[590px] pr-1">
                {activeTab === 'forensics' && (
                  <>
                    <div className="grid grid-cols-3 gap-3 text-xs">
                      <div className="p-3 rounded-lg muted-surface">
                        <div className="text-muted">Risk Score</div>
                        <div className="text-lg font-bold font-mono text-rose-500">{latestRun.risk_score}/100</div>
                      </div>
                      <div className="p-3 rounded-lg muted-surface">
                        <div className="text-muted">Recommended Payable</div>
                        <div className="text-lg font-bold font-mono text-emerald-500">
                          {formatINR(latestRun.validation_result?.recommended_payable_amount)}
                        </div>
                      </div>
                      <div className="p-3 rounded-lg muted-surface">
                        <div className="text-muted">Disputed / Hold</div>
                        <div className="text-lg font-bold font-mono text-amber-500">
                          {formatINR(latestRun.validation_result?.disputed_amount)}
                        </div>
                      </div>
                    </div>

                    <div className="p-3 rounded-lg muted-surface text-xs">
                      <div className="font-semibold">Priority Score {latestRun.priority_score}/100</div>
                      <div className="text-muted mt-0.5">{latestRun.priority_explanation}</div>
                    </div>

                    {latestRun.contradictions?.length > 0 && (
                      <div className="space-y-2">
                        <div className="text-xs font-semibold text-rose-500 uppercase">Contradictions Found</div>
                        {latestRun.contradictions.map((c: any, idx: number) => (
                          <div key={idx} className="p-3 rounded-lg border border-rose-500/30 bg-rose-500/5 text-xs space-y-1">
                            <div className="font-semibold">{c.source_a} &harr; {c.source_b}</div>
                            <div>&bull; {c.claim_a}</div>
                            <div>&bull; {c.claim_b}</div>
                            <div className="font-mono font-semibold text-rose-500">Discrepancy Value: {formatINR(c.financial_impact)}</div>
                          </div>
                        ))}
                      </div>
                    )}

                    {detail.exceptions?.length > 0 && (
                      <div className="space-y-2">
                        <div className="text-xs font-semibold uppercase text-muted">Detected Exceptions</div>
                        {detail.exceptions.map((ex: any) => (
                          <div key={ex.id} className="p-3 rounded-lg muted-surface text-xs space-y-1">
                            <div className="flex justify-between font-semibold">
                              <span>{ex.title}</span>
                              <span className="text-amber-500">{ex.status}</span>
                            </div>
                            <div className="text-muted">Expected: {ex.expected_value} | Actual: {ex.actual_value}</div>
                            <div>{ex.description}</div>
                          </div>
                        ))}
                      </div>
                    )}

                    {latestRun.status === 'WAITING_HUMAN' && (
                      <div className="p-4 rounded-xl border-2 border-amber-500/50 bg-amber-500/10 space-y-3">
                        <div className="flex items-center gap-2 text-amber-500 font-bold text-sm">
                          <AlertTriangle className="w-4 h-4" />
                          Human approval required (LangGraph Checkpoint Paused)
                        </div>
                        <p className="text-xs">{latestRun.summary}</p>
                        <div className="flex flex-wrap gap-2 items-center">
                          <select
                            value={reviewerRole}
                            onChange={(e) => setReviewerRole(e.target.value)}
                            className="px-2.5 py-1.5 rounded-lg text-xs border border-amber-500/40 bg-transparent"
                          >
                            <option value="AP_MANAGER" className="bg-slate-900">Role: AP_MANAGER</option>
                            <option value="CFO" className="bg-slate-900">Role: CFO</option>
                            <option value="AP_ANALYST" className="bg-slate-900">Role: AP_ANALYST</option>
                          </select>
                          <input
                            value={decisionComment}
                            onChange={(e) => setDecisionComment(e.target.value)}
                            placeholder="Reviewer justification comment..."
                            className="flex-1 min-w-[180px] px-3 py-1.5 rounded-lg text-xs border border-amber-500/40 bg-transparent"
                          />
                        </div>
                        <div className="flex flex-wrap gap-2">
                          <button onClick={() => handleDecision('APPROVED')} disabled={running} className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold">
                            Approve & Resume Graph
                          </button>
                          <button onClick={() => handleDecision('REJECTED')} disabled={running} className="px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold">
                            Reject
                          </button>
                          <button onClick={() => handleDecision('ESCALATED')} disabled={running} className="px-3 py-1.5 rounded-lg bg-amber-600 text-white text-xs font-semibold">
                            Escalate to CFO
                          </button>
                          <button onClick={() => handleDecision('FALSE_POSITIVE')} disabled={running} className="px-3 py-1.5 rounded-lg muted-surface text-xs font-semibold">
                            Mark False Positive
                          </button>
                        </div>
                      </div>
                    )}

                    {(latestRun.resolution_proposal?.drafted_email_id || latestRun.resolution_proposal?.voice_verification_call_id) && (
                      <div className="flex flex-wrap gap-2 text-xs">
                        {latestRun.resolution_proposal?.drafted_email_id && (
                          <Link to="/fraud" className="px-3 py-1.5 rounded-lg bg-blue-600/15 text-blue-500 font-semibold">
                            Review Drafted Vendor Email ({latestRun.resolution_proposal.drafted_email_id}) &rarr;
                          </Link>
                        )}
                        {latestRun.resolution_proposal?.voice_verification_call_id && (
                          <Link to="/voice" className="px-3 py-1.5 rounded-lg bg-rose-600/15 text-rose-500 font-semibold">
                            Initiate Trusted-Contact Voice Call &rarr;
                          </Link>
                        )}
                      </div>
                    )}
                  </>
                )}

                {activeTab === 'timeline' && (
                  <div className="space-y-2">
                    {(latestRun.timeline || []).map((t: any, i: number) => (
                      <div key={i} className="p-3 rounded-lg muted-surface text-xs">
                        <div className="flex justify-between font-semibold">
                          <span className="text-blue-500">{t.agent}</span>
                          <span className="font-mono text-[10px] text-muted">{t.step}</span>
                        </div>
                        <div className="font-medium mt-0.5">{t.title}</div>
                        <div className="text-muted mt-0.5">{t.detail}</div>
                      </div>
                    ))}
                  </div>
                )}

                {activeTab === 'mcp' && (
                  <div className="space-y-2">
                    {(latestRun.mcp_trace || []).map((t: any, i: number) => (
                      <div key={i} className="p-3 rounded-lg muted-surface text-xs space-y-1">
                        <div className="flex justify-between font-mono font-semibold">
                          <span className="text-emerald-500">{t.tool}()</span>
                          <span className="text-muted">{t.latency_ms}ms • {t.transport}</span>
                        </div>
                        <div className="font-mono text-[11px] text-muted">args: {JSON.stringify(t.arguments)}</div>
                        <pre className="text-[11px] overflow-x-auto p-2 rounded bg-slate-950/60 text-slate-200 max-h-32">
                          {JSON.stringify(t.result, null, 2)}
                        </pre>
                      </div>
                    ))}
                  </div>
                )}

                {activeTab === 'memory' && (
                  <div className="space-y-3 text-xs">
                    {latestRun.memory_conflict_detected && (
                      <div className="p-3 rounded-lg bg-amber-500/15 border border-amber-500/40 text-amber-400 font-semibold">
                        Memory Conflict Detected: Historical memory differs from active contract/policy. Current verified terms prioritized!
                      </div>
                    )}
                    {(latestRun.hindsight_events || []).map((ev: any, i: number) => (
                      <div key={i} className="p-3 rounded-lg muted-surface space-y-1.5">
                        <div className="flex justify-between font-semibold">
                          <span className="text-purple-400">{ev.operation}</span>
                          <span className="font-mono text-[11px]">{ev.backend}</span>
                        </div>
                        <div className="whitespace-pre-wrap">{ev.reflection || ev.content}</div>
                      </div>
                    ))}
                  </div>
                )}

                {activeTab === 'graph' && (
                  <div className="space-y-2 text-xs">
                    {latestRun.graph_findings?.length ? (
                      latestRun.graph_findings.map((g: any, i: number) => (
                        <div key={i} className="p-3 rounded-lg border border-amber-500/30 bg-amber-500/5 space-y-1">
                          <div className="font-semibold text-amber-400">{g.anomaly_type} ({Math.round(g.confidence * 100)}% conf)</div>
                          <div>{g.reason}</div>
                          <div className="font-mono text-muted">Relationship: {g.relationship_type}</div>
                        </div>
                      ))
                    ) : (
                      <div className="p-4 text-muted text-center">No suspicious cross-vendor graph anomalies for this vendor.</div>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
