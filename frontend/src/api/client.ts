const API_BASE = '/api/v1';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      ...(options?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(options?.headers || {}),
    },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    let detail = text;
    try {
      const parsed = JSON.parse(text);
      detail = parsed.detail || text;
    } catch {
      // ignore
    }
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return res.json();
}

export const api = {
  getHealth: () => request<any>('/health'),
  getIntegrations: () => request<any>('/integrations/status'),
  getDashboard: () => request<any>('/dashboard/overview'),
  getDocuments: () => request<any[]>('/documents'),
  getDocument: (id: string) => request<any>(`/documents/${id}`),
  reextractDocument: (id: string) => request<any>(`/documents/${id}/extract`, { method: 'POST' }),
  uploadDocument: (formData: FormData) => request<any>('/documents/upload', { method: 'POST', body: formData }),
  correctField: (fieldId: string, body: { new_value: string; corrected_by: string; reason: string }) =>
    request<any>(`/fields/${fieldId}/correct`, { method: 'POST', body: JSON.stringify(body) }),
  getInvoices: () => request<any[]>('/invoices'),
  getInvoiceDetail: (id: string) => request<any>(`/invoices/${id}`),
  investigateInvoice: (id: string, body: { mode: string; actor: string; actor_role: string }) =>
    request<any>(`/invoices/${id}/investigate`, { method: 'POST', body: JSON.stringify(body) }),
  compareMemory: (id: string) => request<any>(`/invoices/${id}/compare-memory`, { method: 'POST' }),
  getInvestigations: () => request<any[]>('/investigations'),
  getExceptions: () => request<any[]>('/exceptions'),
  getApprovals: () => request<any[]>('/approvals'),
  decideApproval: (
    threadId: string,
    body: { decision: string; reviewer: string; reviewer_role: string; comment: string }
  ) => request<any>(`/approvals/${threadId}/decide`, { method: 'POST', body: JSON.stringify(body) }),
  getMcpTraces: () => request<any>('/mcp/traces'),
  getVendors: () => request<any[]>('/vendors'),
  getContracts: () => request<any[]>('/contracts'),
  getPayments: () => request<any[]>('/payments'),
  getPolicies: () => request<any>('/policies'),
  createPolicy: (body: any) => request<any>('/policies', { method: 'POST', body: JSON.stringify(body) }),
  getAuditEvents: () => request<any[]>('/audit-events'),
  getEvaluation: () => request<any>('/analytics/evaluation'),
  getAnalyticsCharts: () => request<any>('/analytics/charts'),
  getForensicDossier: (runId: string) => request<any>(`/investigations/${runId}/dossier`),
  getMemoryBanks: () => request<any>('/memory/banks'),
  queryMemory: (body: { org_id?: string; vendor_id?: string; query: string; mode: 'recall' | 'reflect' }) =>
    request<any>('/memory/query', { method: 'POST', body: JSON.stringify(body) }),
  getGraph: () => request<any>('/graph'),
  queryGraph: (body: { question: string; vendor_id?: string }) =>
    request<any>('/graph/query', { method: 'POST', body: JSON.stringify(body) }),
  getEmails: () => request<any[]>('/emails'),
  approveSendEmail: (emailId: string, body: { approved_by: string; reviewer_role: string; edited_subject?: string; edited_body?: string }) =>
    request<any>(`/emails/${emailId}/approve-send`, { method: 'POST', body: JSON.stringify(body) }),
  ingestEmailReply: (body: { vendor_id: string; invoice_id?: string; investigation_id?: string; sender_email: string; subject: string; body: string }) =>
    request<any>('/webhooks/email-reply', { method: 'POST', body: JSON.stringify(body) }),
  getVoiceCalls: () => request<any[]>('/voice-calls'),
  initiateVoiceCall: (body: { vendor_id: string; investigation_id?: string; authorized_by: string; reviewer_role: string }) =>
    request<any>('/voice-calls/initiate', { method: 'POST', body: JSON.stringify(body) }),
  recordVoiceOutcome: (callId: string, body: { outcome: string; notes: string; recorded_by: string }) =>
    request<any>(`/voice-calls/${callId}/outcome`, { method: 'POST', body: JSON.stringify(body) }),
  launchScenario: (scenario: string, mode = 'FORENSICS') =>
    request<any>(`/demo/launch/${scenario}?mode=${mode}`, { method: 'POST' }),
  resetDemo: () => request<any>('/demo/reset', { method: 'POST' }),
};

export function formatINR(val: string | number | undefined | null): string {
  const num = Number(val ?? 0);
  if (Number.isNaN(num)) return '₹0.00';
  return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 }).format(num);
}
