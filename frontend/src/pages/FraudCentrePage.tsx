import React, { useEffect, useState } from 'react';
import { Mail, Send, ShieldAlert } from 'lucide-react';
import { api } from '../api/client';

export const FraudCentrePage: React.FC = () => {
  const [emails, setEmails] = useState<any[]>([]);
  const [vendors, setVendors] = useState<any[]>([]);
  const [replyVendor, setReplyVendor] = useState('VND-ABC-03');
  const [replyInvoice, setReplyInvoice] = useState('INV-2026-3003');
  const [replySender, setReplySender] = useState('billing@abctech.co.in');
  const [replyBody, setReplyBody] = useState('We acknowledge CNT-ABC-2026 Clause 4.2 and will issue a Credit Note revising unit price to INR 1,000.00.');
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const load = () => {
    api.getEmails().then(setEmails);
    api.getVendors().then(setVendors);
  };

  useEffect(() => {
    load();
  }, []);

  const approveSend = async (emailId: string) => {
    const res = await api.approveSendEmail(emailId, { approved_by: 'Priya Sharma', reviewer_role: 'AP_MANAGER' });
    setStatusMsg(`Email ${res.email_id} authorized & processed via ${res.sent_via}`);
    load();
  };

  const simulateReply = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await api.ingestEmailReply({
      vendor_id: replyVendor,
      invoice_id: replyInvoice,
      sender_email: replySender,
      subject: `Re: Clarification for ${replyInvoice}`,
      body: replyBody,
    });
    setStatusMsg(`Inbound reply ${res.email_id} ingested (${res.direction}). Autonomous ledger update blocked until human verification.`);
    load();
  };

  const nexus = vendors.find((v) => v.id === 'VND-NEXUS-02');

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold flex items-center gap-2">
          <ShieldAlert className="w-5 h-5 text-rose-500" /> Fraud & Business Email Compromise (BEC) Centre
        </h1>
        <p className="text-xs text-muted">
          Forensic domain impersonation reports, controlled vendor email approvals, and untrusted inbound reply ingestion.
        </p>
      </div>

      {statusMsg && (
        <div className="p-3 rounded-xl bg-blue-500/10 border border-blue-500/30 text-blue-400 text-xs">{statusMsg}</div>
      )}

      {/* BEC Forensic Report for Scenario B */}
      {nexus && (
        <div className="card-surface rounded-xl p-5 border border-rose-500/40 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-rose-500">BEC Forensic Report — Nexus Cloud Components (INV-2026-2002)</h2>
            <span className="px-2.5 py-0.5 rounded-full bg-rose-500/20 text-rose-500 text-[11px] font-bold">PAYMENT ON HOLD</span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <div className="p-3 rounded-lg muted-surface">
              <div className="text-muted">Approved Email Domain</div>
              <div className="font-mono font-bold text-emerald-500 mt-0.5">{nexus.approved_domain}</div>
            </div>
            <div className="p-3 rounded-lg muted-surface">
              <div className="text-muted">Incoming Email Domain</div>
              <div className="font-mono font-bold text-rose-500 mt-0.5">vendor-billing.co (Lookalike!)</div>
            </div>
            <div className="p-3 rounded-lg muted-surface">
              <div className="text-muted">Approved Bank Reference</div>
              <div className="font-mono font-bold mt-0.5">{nexus.bank_name} {nexus.bank_account_masked} ({nexus.ifsc_code})</div>
            </div>
            <div className="p-3 rounded-lg muted-surface">
              <div className="text-muted">Proposed Unverified Bank</div>
              <div className="font-mono font-bold text-amber-500 mt-0.5">ICICI Bank ****9904 (ICIC0007788)</div>
            </div>
          </div>
          <div className="text-xs text-muted">
            <strong>Security Rule Enforced:</strong> Phone number inside suspicious email (+91-90000-11223) is untrusted and blocked. Verification must use registered VP Finance <strong>{nexus.trusted_contact_name}</strong> ({nexus.trusted_contact_phone_masked}).
          </div>
        </div>
      )}

      {/* Email Timeline & Approval Queue */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 card-surface rounded-xl p-5 space-y-3">
          <h2 className="text-sm font-semibold flex items-center gap-2">
            <Mail className="w-4 h-4 text-blue-500" /> Vendor Correspondence & Approval Gate
          </h2>
          <div className="space-y-3">
            {emails.map((m) => (
              <div key={m.id} className="p-3.5 rounded-xl muted-surface text-xs space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono font-bold">{m.id} • {m.direction}</span>
                  <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                    m.approval_status === 'PENDING_APPROVAL' ? 'bg-amber-500/20 text-amber-500' : 'bg-blue-500/20 text-blue-400'
                  }`}>
                    {m.approval_status} {m.sent_via ? `(${m.sent_via})` : ''}
                  </span>
                </div>
                <div><strong>From:</strong> {m.sender_email} &rarr; <strong>To:</strong> {m.recipient_email}</div>
                <div><strong>Subject:</strong> {m.subject}</div>
                <pre className="whitespace-pre-wrap font-sans text-muted bg-slate-950/30 p-2 rounded">{m.body}</pre>
                {m.bec_flags?.length > 0 && (
                  <div className="text-rose-400 font-mono text-[11px]">BEC Flags: {m.bec_flags.join(', ')}</div>
                )}
                {m.approval_status === 'PENDING_APPROVAL' && (
                  <button
                    onClick={() => approveSend(m.id)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold"
                  >
                    <Send className="w-3.5 h-3.5" /> Explicit Human Approve & Send Email
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* Inbound Reply Webhook Simulator (Scenario C) */}
        <form onSubmit={simulateReply} className="lg:col-span-5 card-surface rounded-xl p-5 space-y-3 h-fit">
          <h2 className="text-sm font-semibold">Inbound Vendor Reply Webhook (Scenario C)</h2>
          <p className="text-xs text-muted">
            Ingest a vendor reply through the webhook. Replies are extracted and checked against contract terms, never auto-approving ledger changes.
          </p>
          <div>
            <label className="block text-xs mb-1">Vendor</label>
            <select value={replyVendor} onChange={(e) => setReplyVendor(e.target.value)} className="w-full px-3 py-2 rounded-lg text-xs border border-slate-300 dark:border-slate-700 bg-transparent">
              <option value="VND-ABC-03" className="bg-slate-900">ABC Technologies Ltd (VND-ABC-03)</option>
              <option value="VND-NEXUS-02" className="bg-slate-900">Nexus Cloud Components (VND-NEXUS-02)</option>
              <option value="VND-APEX-01" className="bg-slate-900">Apex Electronics (VND-APEX-01)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs mb-1">Sender Email</label>
            <input value={replySender} onChange={(e) => setReplySender(e.target.value)} className="w-full px-3 py-2 rounded-lg text-xs border border-slate-300 dark:border-slate-700 bg-transparent" />
          </div>
          <div>
            <label className="block text-xs mb-1">Reply Body</label>
            <textarea rows={4} value={replyBody} onChange={(e) => setReplyBody(e.target.value)} className="w-full px-3 py-2 rounded-lg text-xs border border-slate-300 dark:border-slate-700 bg-transparent" />
          </div>
          <button type="submit" className="w-full py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold">
            Ingest Vendor Reply via Webhook
          </button>
        </form>
      </div>
    </div>
  );
};
