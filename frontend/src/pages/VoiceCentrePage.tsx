import React, { useEffect, useState } from 'react';
import { PhoneCall, ShieldCheck } from 'lucide-react';
import { api } from '../api/client';

export const VoiceCentrePage: React.FC = () => {
  const [calls, setCalls] = useState<any[]>([]);
  const [vendorId, setVendorId] = useState('VND-NEXUS-02');
  const [role, setRole] = useState('CFO');
  const [msg, setMsg] = useState<string | null>(null);

  const load = () => {
    api.getVoiceCalls().then(setCalls);
  };

  useEffect(() => {
    load();
  }, []);

  const initiateCall = async () => {
    setMsg(null);
    try {
      const res = await api.initiateVoiceCall({
        vendor_id: vendorId,
        authorized_by: role === 'CFO' ? 'Vikram Mehta' : 'Priya Sharma',
        reviewer_role: role,
      });
      setMsg(`Call ${res.call_id} initiated via ${res.provider_mode} to trusted contact ${res.trusted_contact_name} (${res.trusted_contact_phone_masked}). Verification outcome still pending!`);
      load();
    } catch (e: any) {
      setMsg(e.message);
    }
  };

  const recordOutcome = async (callId: string, outcome: string) => {
    await api.recordVoiceOutcome(callId, {
      outcome,
      notes: outcome === 'COMPLETED_DENIED' ? 'Registered VP Finance denied requesting any ICICI bank change. Confirmed BEC attack!' : 'Verified authorized bank update.',
      recorded_by: 'Vikram Mehta',
    });
    load();
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold flex items-center gap-2">
          <PhoneCall className="w-5 h-5 text-blue-500" /> Agentic Voice Verification Centre (Twilio Programmable Voice)
        </h1>
        <p className="text-xs text-muted">
          Calls ONLY pre-registered trusted vendor contacts, never reveals existing bank numbers, and requires explicit authorized initiation.
        </p>
      </div>

      {msg && <div className="p-3 rounded-xl bg-blue-500/10 border border-blue-500/30 text-blue-400 text-xs">{msg}</div>}

      <div className="card-surface rounded-xl p-5 flex flex-wrap items-center gap-3 text-xs">
        <select value={vendorId} onChange={(e) => setVendorId(e.target.value)} className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent">
          <option value="VND-NEXUS-02" className="bg-slate-900">Nexus Cloud Components (VP Finance: Rajesh Menon)</option>
          <option value="VND-APEX-01" className="bg-slate-900">Apex Electronics (Kavita Iyer)</option>
          <option value="VND-ABC-03" className="bg-slate-900">ABC Technologies (Anand Kulkarni)</option>
        </select>
        <select value={role} onChange={(e) => setRole(e.target.value)} className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent font-semibold">
          <option value="CFO" className="bg-slate-900">Authorize as CFO</option>
          <option value="AP_MANAGER" className="bg-slate-900">Authorize as AP_MANAGER</option>
        </select>
        <button onClick={initiateCall} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-semibold">
          <PhoneCall className="w-3.5 h-3.5" /> Initiate Trusted-Contact Call
        </button>
      </div>

      <div className="space-y-3">
        {calls.map((c) => (
          <div key={c.id} className="card-surface rounded-xl p-5 text-xs space-y-2">
            <div className="flex flex-wrap justify-between gap-2">
              <div className="font-mono font-bold">
                {c.id} • {c.trusted_contact_name} ({c.trusted_contact_phone_masked})
              </div>
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-800 font-mono text-[10px]">{c.provider_mode}</span>
                <span className="px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-500 font-bold text-[10px]">{c.status}</span>
              </div>
            </div>
            <div className="p-2.5 rounded-lg muted-surface italic">Script: "{c.script_text}"</div>
            <div className="text-muted">{c.outcome_notes}</div>
            {(c.status === 'INITIATED' || c.status === 'AWAITING_HUMAN_INITIATION') && (
              <div className="flex gap-2 pt-1">
                <button onClick={() => recordOutcome(c.id, 'COMPLETED_DENIED')} className="px-3 py-1.5 rounded-lg bg-rose-600 text-white font-semibold">
                  Record Outcome: Contact DENIED Change (BEC Confirmed)
                </button>
                <button onClick={() => recordOutcome(c.id, 'COMPLETED_VERIFIED')} className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 text-white font-semibold">
                  <ShieldCheck className="w-3.5 h-3.5" /> Record Outcome: Verified
                </button>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};
