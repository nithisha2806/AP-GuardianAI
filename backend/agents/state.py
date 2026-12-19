from typing import Any, Dict, List, Optional
from typing_extensions import TypedDict


class InvestigationState(TypedDict, total=False):
    investigation_id: str
    org_id: str
    invoice_id: str
    vendor_id: str
    thread_id: str
    mode: str  # STANDARD | FORENSICS | NO_MEMORY
    actor: str
    actor_role: str

    # Document & ERP context
    doc_extraction_results: List[Dict[str, Any]]
    mcp_trace: List[Dict[str, Any]]
    vendor_data: Dict[str, Any]
    po_data: Dict[str, Any]
    po_items: List[Dict[str, Any]]
    grn_data: Dict[str, Any]
    contracts_data: List[Dict[str, Any]]
    invoice_history: List[Dict[str, Any]]
    active_policy: Dict[str, Any]
    vendor_changes: List[Dict[str, Any]]

    # Analysis outputs
    validation_result: Dict[str, Any]
    bec_check: Dict[str, Any]
    bank_changed: bool
    splitting_finding: Optional[Dict[str, Any]]
    duplicate_finding: Optional[Dict[str, Any]]
    findings: List[Dict[str, Any]]
    contradictions: List[Dict[str, Any]]

    # Hindsight & GraphRAG
    hindsight_events: List[Dict[str, Any]]
    memory_assisted: bool
    memory_conflict_detected: bool
    memory_reflection: str
    graph_findings: List[Dict[str, Any]]
    graph_paths: List[str]

    # Scoring, Proposal, HITL & Audit
    risk_score: int
    priority_score: int
    priority_explanation: str
    requires_human_approval: bool
    required_role: str
    approval_request_id: Optional[str]
    created_exception_ids: List[str]
    drafted_email_id: Optional[str]
    voice_call_id: Optional[str]
    resolution_proposal: Dict[str, Any]

    # Human decision from LangGraph interrupt() resume
    human_decision: Optional[Dict[str, Any]]

    # User-facing timeline & forensic evidence chain
    timeline: List[Dict[str, Any]]
    forensic_chain: List[Dict[str, Any]]
    summary: str
    final_status: str
    started_at_ms: int
