import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, ShieldAlert } from 'lucide-react';
import { api, formatINR } from '../api/client';
import { useDemoPresenter } from '../context/DemoPresenterContext';

export const ApprovalCentrePage: React.FC = () => {
  const presenter = useDemoPresenter();
  const [approvals, setApprovals] = useState<any[]>([]);
  const [reviewerRole, setReviewerRole] = useState('AP_MANAGER');
  const [reviewerName, setReviewerName] = useState('Priya Sharma');
  const [comments, setComments] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    api.getApprovals().then(setApprovals);
  };

  useEffect(() => {
    load();
  }, []);

  // Auto-approve Scenario A checkpoint live during Guided Video Tour so judges see HITL resumption
  useEffect(() => {
    if (!presenter.active) return;
    if (presenter.steps[presenter.stepIdx]?.id === 'hitl-approvals' && presenter.stepElapsedSec === 8) {
      const target = approvals.find((a) => a.status === 'PENDING' && a.required_role !== 'CFO');
      if (target) {
        decide(target.thread_id, 'APPROVED');
      }
    }
  }, [presenter.active, presenter.stepIdx, presenter.stepElapsedSec, approvals]);

  const decide = async (threadId: string, decision: string) => {
    setBusy(threadId);
    setError(null);
    try {
      await api.decideApproval(threadId, {
        decision,
        reviewer: reviewerName,
        reviewer_role: reviewerRole,
        comment: comments[threadId] || `${decision} via Human Approval Centre`,
      });
      load();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold">Human-in-the-Loop Approval Centre</h1>
          <p className="text-xs text-muted">
            LangGraph stateful interrupts paused on persistent checkpoints. Decisions resume workflows and teach Hindsight.
          </p>
        </div>

        <div className="flex items-center gap-2 card-surface px-3 py-2 rounded-xl text-xs">
          <span className="text-muted">Acting As:</span>
          <input
            value={reviewerName}
            onChange={(e) => setReviewerName(e.target.value)}
            className="w-32 px-2 py-1 rounded border border-slate-300 dark:border-slate-700 bg-transparent"
          />
          <select
            value={reviewerRole}
            onChange={(e) => setReviewerRole(e.target.value)}
            className="px-2 py-1 rounded border border-slate-300 dark:border-slate-700 bg-transparent font-semibold"
          >
            <option value="AP_MANAGER" className="bg-slate-900">AP_MANAGER</option>
            <option value="CFO" className="bg-slate-900">CFO</option>
            <option value="AP_ANALYST" className="bg-slate-900">AP_ANALYST</option>
          </select>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-500 text-xs font-medium">
          RBAC / Policy Guard: {error}
        </div>
      )}

      {approvals.length === 0 ? (
        <div className="card-surface rounded-xl p-10 text-center text-sm text-muted">
          No approval requests yet. Launch Scenario A, B, or C in Judge Demo Mode to see a live LangGraph interrupt pause here.
        </div>
      ) : (
        <div className="space-y-4">
          {approvals.map((a) => (
            <div
              key={a.id}
              className={`card-surface rounded-xl p-5 space-y-3 ${
                a.status === 'PENDING' ? 'border-amber-500/50' : ''
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  {a.status === 'PENDING' ? (
                    <AlertTriangle className="w-4 h-4 text-amber-500" />
                  ) : (
                    <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                  )}
                  <span className="font-mono font-bold text-sm">{a.id}</span>
                  <Link to={`/investigate/${a.invoice_id}`} className="text-xs font-semibold text-blue-500 hover:underline">
                    Invoice {a.invoice_id}
                  </Link>
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-200 dark:bg-slate-800">
                    Required Role: {a.required_role}
                  </span>
                </div>

                <div className="flex items-center gap-3 text-xs">
                  <span className="font-mono font-bold text-rose-500">Disputed: {formatINR(a.disputed_amount)}</span>
                  <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                    a.status === 'PENDING' ? 'bg-amber-500/20 text-amber-500' : 'bg-emerald-500/20 text-emerald-500'
                  }`}>
                    {a.status === 'PENDING' ? 'Human approval required' : a.status}
                  </span>
                </div>
              </div>

              <p className="text-xs">{a.reason}</p>
              <div className="text-[11px] font-mono text-muted">
                LangGraph Checkpoint Thread: {a.thread_id} • Proposal: {JSON.stringify(a.proposed_action)}
              </div>

              {a.status === 'PENDING' ? (
                <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-2.5">
                  <input
                    value={comments[a.thread_id] || ''}
                    onChange={(e) => setComments((c) => ({ ...c, [a.thread_id]: e.target.value }))}
                    placeholder="Add mandatory reviewer comment / audit note..."
                    className="w-full px-3 py-2 rounded-lg text-xs border border-slate-300 dark:border-slate-700 bg-transparent"
                  />
                  <div className="flex flex-wrap gap-2">
                    <button
                      disabled={busy === a.thread_id}
                      onClick={() => decide(a.thread_id, 'APPROVED')}
                      className="px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
                    >
                      Approve & Resume
                    </button>
                    <button
                      disabled={busy === a.thread_id}
                      onClick={() => decide(a.thread_id, 'REJECTED')}
                      className="px-3.5 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold"
                    >
                      Reject
                    </button>
                    <button
                      disabled={busy === a.thread_id}
                      onClick={() => decide(a.thread_id, 'MORE_EVIDENCE')}
                      className="px-3.5 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-semibold"
                    >
                      Request Additional Evidence
                    </button>
                    <button
                      disabled={busy === a.thread_id}
                      onClick={() => decide(a.thread_id, 'ESCALATED')}
                      className="px-3.5 py-1.5 rounded-lg bg-amber-600 text-white text-xs font-semibold"
                    >
                      Escalate
                    </button>
                    <button
                      disabled={busy === a.thread_id}
                      onClick={() => decide(a.thread_id, 'FALSE_POSITIVE')}
                      className="px-3.5 py-1.5 rounded-lg muted-surface text-xs font-semibold"
                    >
                      Mark False Positive
                    </button>
                  </div>
                </div>
              ) : (
                <div className="text-xs text-muted pt-1">
                  Decided by <strong>{a.decision_by}</strong> ({a.decision_role}) — "{a.decision_comment}"
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
