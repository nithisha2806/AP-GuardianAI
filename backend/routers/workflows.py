import asyncio
import json
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from backend.agents.investigation_graph import resume_investigation, start_investigation
from backend.config import settings
from backend.database import get_db
from backend.models import (
    Contract,
    EmailMessage,
    HindsightLocalMemory,
    HumanApprovalRequest,
    InvestigationRun,
    Invoice,
    VoiceVerificationCall,
)
from backend.schemas import (
    ApprovalDecisionRequest,
    EmailSendApprovalRequest,
    GraphQueryRequest,
    HindsightQueryRequest,
    InboundEmailWebhook,
    InvestigateRequest,
    VoiceCallInitiateRequest,
    VoiceCallOutcomeRequest,
)
from backend.seed.seed_data import seed_all
from backend.services.email_service import email_service
from backend.services.graph_service import graph_service
from backend.services.hindsight_service import hindsight_service
from backend.services.voice_service import voice_service

router = APIRouter(prefix="/api/v1", tags=["workflows"])


def _serialize_run(r: InvestigationRun) -> Dict[str, Any]:
    return {
        "id": r.id,
        "invoice_id": r.invoice_id,
        "thread_id": r.thread_id,
        "mode": r.mode,
        "status": r.status,
        "risk_score": r.risk_score,
        "priority_score": r.priority_score,
        "priority_explanation": r.priority_explanation,
        "memory_assisted": r.memory_assisted,
        "memory_conflict_detected": r.memory_conflict_detected,
        "summary": r.summary,
        "contradictions": r.contradictions_json,
        "validation_result": r.validation_result_json,
        "resolution_proposal": r.resolution_proposal_json,
        "timeline": r.timeline_json,
        "mcp_trace": r.mcp_trace_json,
        "hindsight_events": r.hindsight_events_json,
        "graph_findings": r.graph_findings_json,
        "forensic_chain": r.forensic_chain_json,
        "duration_ms": r.duration_ms,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
    }


@router.post("/invoices/{invoice_id}/investigate")
def run_invoice_investigation(invoice_id: str, payload: InvestigateRequest, db: Session = Depends(get_db)):
    try:
        run = start_investigation(db, invoice_id=invoice_id, mode=payload.mode, actor=payload.actor, actor_role=payload.actor_role)
        return _serialize_run(run)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/invoices/{invoice_id}/compare-memory")
def compare_memory_vs_no_memory(invoice_id: str, db: Session = Depends(get_db)):
    """Execute genuine NO_MEMORY baseline vs STANDARD Hindsight-enabled run and diff results."""
    try:
        no_mem = start_investigation(db, invoice_id=invoice_id, mode="NO_MEMORY", actor="Judge Comparator", actor_role="AP_MANAGER")
        with_mem = start_investigation(db, invoice_id=invoice_id, mode="STANDARD", actor="Judge Comparator", actor_role="AP_MANAGER")
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    recalled_count = sum(e.get("memories_count", 0) for e in (with_mem.hindsight_events_json or []))
    return {
        "invoice_id": invoice_id,
        "without_hindsight": _serialize_run(no_mem),
        "with_hindsight": _serialize_run(with_mem),
        "delta": {
            "memories_recalled": recalled_count,
            "memory_assisted_changed": with_mem.memory_assisted != no_mem.memory_assisted,
            "risk_score_delta": with_mem.risk_score - no_mem.risk_score,
            "conflict_detected": with_mem.memory_conflict_detected,
            "explanation": (
                f"Hindsight retrieved {recalled_count} verified prior incident(s) explaining recurring vendor pattern and historical resolution."
                if recalled_count > 0
                else "No prior memories existed for this vendor yet; once human approves this case, Hindsight retains it for future invoices."
            ),
        },
    }


@router.get("/investigations")
def list_investigations(db: Session = Depends(get_db)):
    runs = db.query(InvestigationRun).filter_by(org_id=settings.default_org_id).order_by(InvestigationRun.created_at.desc()).all()
    return [_serialize_run(r) for r in runs]


@router.get("/investigations/{run_id}")
def get_investigation(run_id: str, db: Session = Depends(get_db)):
    r = db.query(InvestigationRun).filter_by(id=run_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Investigation run not found")
    return _serialize_run(r)


@router.get("/investigations/{run_id}/stream")
async def stream_investigation(run_id: str, db: Session = Depends(get_db)):
    async def event_gen():
        r = db.query(InvestigationRun).filter_by(id=run_id).first()
        if not r:
            yield {"event": "error", "data": json.dumps({"error": "Not found"})}
            return
        for idx, step in enumerate(r.timeline_json or []):
            yield {"event": "timeline_step", "data": json.dumps({"index": idx, **step})}
            await asyncio.sleep(0.05)
        yield {"event": "status", "data": json.dumps({"status": r.status, "risk_score": r.risk_score})}

    return EventSourceResponse(event_gen())


@router.get("/approvals")
def list_approvals(db: Session = Depends(get_db)):
    reqs = db.query(HumanApprovalRequest).filter_by(org_id=settings.default_org_id).order_by(HumanApprovalRequest.created_at.desc()).all()
    return [
        {
            "id": a.id,
            "investigation_id": a.investigation_id,
            "exception_id": a.exception_id,
            "invoice_id": a.invoice_id,
            "thread_id": a.thread_id,
            "required_role": a.required_role,
            "reason": a.reason,
            "disputed_amount": str(a.disputed_amount),
            "proposed_action": a.proposed_action_json,
            "status": a.status,
            "decision_by": a.decision_by,
            "decision_role": a.decision_role,
            "decision_comment": a.decision_comment,
            "decided_at": a.decided_at.isoformat() if a.decided_at else None,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in reqs
    ]


@router.post("/approvals/{thread_id}/decide")
def decide_approval(thread_id: str, payload: ApprovalDecisionRequest, db: Session = Depends(get_db)):
    try:
        run = resume_investigation(
            db,
            thread_id=thread_id,
            decision=payload.decision,
            reviewer=payload.reviewer,
            reviewer_role=payload.reviewer_role,
            comment=payload.comment,
        )
        return _serialize_run(run)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/mcp/traces")
def list_mcp_traces(db: Session = Depends(get_db)):
    runs = db.query(InvestigationRun).filter_by(org_id=settings.default_org_id).order_by(InvestigationRun.created_at.desc()).limit(15).all()
    traces = []
    for r in runs:
        for t in r.mcp_trace_json or []:
            traces.append({"investigation_id": r.id, "invoice_id": r.invoice_id, **t})
    return {
        "server_name": "APGuardianERPServer",
        "sdk": "Official Python MCP SDK (mcp.server.MCPServer)",
        "total_calls": len(traces),
        "traces": traces,
    }


@router.get("/memory/banks")
def list_memory_banks(db: Session = Depends(get_db)):
    rows = db.query(HindsightLocalMemory).filter_by(org_id=settings.default_org_id).order_by(HindsightLocalMemory.created_at.desc()).all()
    banks: Dict[str, int] = {}
    for r in rows:
        banks[r.bank_id] = banks.get(r.bank_id, 0) + 1
    return {
        "backend": settings.integration_status()["hindsight"],
        "banks": [{"bank_id": k, "entry_count": v} for k, v in banks.items()],
        "memories": [
            {
                "id": r.id,
                "bank_id": r.bank_id,
                "vendor_id": r.vendor_id,
                "operation": r.operation,
                "memory_type": r.memory_type,
                "content": r.content,
                "source_invoice_id": r.source_invoice_id,
                "source_contract_ref": r.source_contract_ref,
                "verified": r.verified,
                "conflict_detected": r.conflict_detected,
                "metadata": r.metadata_json,
                "backend": r.hindsight_backend,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.post("/memory/query")
async def query_hindsight_memory(payload: HindsightQueryRequest, db: Session = Depends(get_db)):
    if payload.mode == "reflect":
        cnt = db.query(Contract).filter_by(vendor_id=payload.vendor_id).first() if payload.vendor_id else None
        return await hindsight_service.reflect(db, org_id=payload.org_id, vendor_id=payload.vendor_id, query=payload.query, current_contract=cnt)
    return await hindsight_service.recall(db, org_id=payload.org_id, vendor_id=payload.vendor_id, query=payload.query)


@router.get("/graph")
def get_knowledge_graph(db: Session = Depends(get_db)):
    return graph_service.sync_and_build_graph(db, settings.default_org_id)


@router.post("/graph/query")
def query_knowledge_graph(payload: GraphQueryRequest, db: Session = Depends(get_db)):
    return graph_service.graphrag_query(db, settings.default_org_id, payload.question, vendor_id=payload.vendor_id)


@router.get("/emails")
def list_emails(db: Session = Depends(get_db)):
    msgs = db.query(EmailMessage).filter_by(org_id=settings.default_org_id).order_by(EmailMessage.created_at.desc()).all()
    return [
        {
            "id": m.id,
            "vendor_id": m.vendor_id,
            "invoice_id": m.invoice_id,
            "investigation_id": m.investigation_id,
            "direction": m.direction,
            "sender_email": m.sender_email,
            "sender_domain": m.sender_domain,
            "recipient_email": m.recipient_email,
            "subject": m.subject,
            "body": m.body,
            "extracted_reply": m.extracted_reply_json,
            "bec_flags": m.bec_flags_json,
            "approval_status": m.approval_status,
            "approved_by": m.approved_by,
            "sent_via": m.sent_via,
            "created_at": m.created_at.isoformat() if m.created_at else None,
        }
        for m in msgs
    ]


@router.post("/emails/{email_id}/approve-send")
def approve_and_send_email(email_id: str, payload: EmailSendApprovalRequest, db: Session = Depends(get_db)):
    try:
        return email_service.approve_and_send(
            db,
            email_id=email_id,
            approved_by=payload.approved_by,
            reviewer_role=payload.reviewer_role,
            edited_subject=payload.edited_subject,
            edited_body=payload.edited_body,
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/webhooks/email-reply")
def ingest_email_reply_webhook(payload: InboundEmailWebhook, db: Session = Depends(get_db)):
    try:
        return email_service.ingest_inbound_reply(
            db,
            vendor_id=payload.vendor_id,
            sender_email=payload.sender_email,
            subject=payload.subject,
            body=payload.body,
            invoice_id=payload.invoice_id,
            investigation_id=payload.investigation_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/voice-calls")
def list_voice_calls(db: Session = Depends(get_db)):
    calls = db.query(VoiceVerificationCall).filter_by(org_id=settings.default_org_id).order_by(VoiceVerificationCall.created_at.desc()).all()
    return [
        {
            "id": c.id,
            "vendor_id": c.vendor_id,
            "investigation_id": c.investigation_id,
            "trusted_contact_name": c.trusted_contact_name,
            "trusted_contact_phone_masked": c.trusted_contact_phone_masked,
            "call_sid": c.call_sid,
            "provider_mode": c.provider_mode,
            "status": c.status,
            "script_text": c.script_text,
            "outcome_notes": c.outcome_notes,
            "authorized_by": c.authorized_by,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        }
        for c in calls
    ]


@router.post("/voice-calls/initiate")
def initiate_voice_call(payload: VoiceCallInitiateRequest, db: Session = Depends(get_db)):
    try:
        return voice_service.initiate_trusted_call(
            db,
            vendor_id=payload.vendor_id,
            authorized_by=payload.authorized_by,
            reviewer_role=payload.reviewer_role,
            investigation_id=payload.investigation_id,
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/voice-calls/{call_id}/outcome")
def record_voice_call_outcome(call_id: str, payload: VoiceCallOutcomeRequest, db: Session = Depends(get_db)):
    try:
        return voice_service.record_outcome(db, call_id=call_id, outcome=payload.outcome, notes=payload.notes, recorded_by=payload.recorded_by)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/demo/reset")
def reset_demo_dataset(db: Session = Depends(get_db)):
    return seed_all(db, force=True)


@router.post("/demo/launch/{scenario}")
def launch_judge_scenario(scenario: str, mode: str = "FORENSICS", db: Session = Depends(get_db)):
    mapping = {
        "scenario_a": "INV-2026-1001",
        "scenario_b": "INV-2026-2002",
        "scenario_c": "INV-2026-3003",
        "splitting": "INV-2026-4001",
        "clean": "INV-2026-5001",
    }
    invoice_id = mapping.get(scenario.lower())
    if not invoice_id:
        raise HTTPException(status_code=400, detail=f"Unknown scenario '{scenario}'. Choose: {list(mapping.keys())}")
    run = start_investigation(db, invoice_id=invoice_id, mode=mode, actor="Judge Demo Mode", actor_role="AP_MANAGER")
    return _serialize_run(run)
