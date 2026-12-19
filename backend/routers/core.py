import base64
import datetime as dt
import hashlib
import math
import subprocess
import uuid
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional

import pymupdf as fitz
from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from backend.config import DATA_DIR, UPLOAD_DOCS_DIR, settings
from backend.database import get_db
from backend.models import (
    ApprovalPolicy,
    AuditEvent,
    Contract,
    DocumentRecord,
    ExceptionCase,
    ExtractedField,
    FieldCorrection,
    GoodsReceipt,
    HindsightLocalMemory,
    HumanApprovalRequest,
    InvestigationRun,
    Invoice,
    PurchaseOrder,
    Vendor,
)
from backend.schemas import FieldCorrectionCreate, PolicyCreateRequest
from backend.services.document_intelligence import document_intelligence_service
from backend.services.evaluation_service import compute_evaluation_metrics

router = APIRouter(prefix="/api/v1", tags=["core"])


@router.get("/health")
def health():
    return {"status": "ok", "service": "AP Guardian AI 2.0", "integrations": settings.integration_status()}


@router.get("/integrations/status")
def integrations_status():
    return settings.integration_status()


@router.get("/dashboard/overview")
def dashboard_overview(db: Session = Depends(get_db)):
    org_id = settings.default_org_id
    invoices = db.query(Invoice).filter_by(org_id=org_id).all()
    exceptions = db.query(ExceptionCase).filter_by(org_id=org_id).all()
    runs = db.query(InvestigationRun).filter_by(org_id=org_id).all()
    vendors = db.query(Vendor).filter_by(org_id=org_id).all()
    approvals = db.query(HumanApprovalRequest).filter_by(org_id=org_id).all()
    corrections = db.query(FieldCorrection).all()
    fields_count = db.query(ExtractedField).count()

    total_value = sum(Decimal(str(i.total_amount)) for i in invoices)
    on_hold_amount = sum(Decimal(str(i.total_amount)) for i in invoices if i.payment_status == "ON_HOLD" or i.status in ("WAITING_APPROVAL", "ON_HOLD", "DISPUTED"))
    dup_exposure = sum(Decimal(str(e.disputed_amount)) for e in exceptions if e.category == "DUPLICATE_INVOICE")
    high_risk_cases = sum(1 for r in runs if r.risk_score >= 70)
    dup_warnings = sum(1 for e in exceptions if e.category == "DUPLICATE_INVOICE")
    repeated_vendor_issues = sum(v.recurring_exception_count for v in vendors)
    avg_time_ms = int(sum(r.duration_ms for r in runs) / len(runs)) if runs else 0
    mem_assisted = sum(1 for r in runs if r.memory_assisted)
    human_corr_rate = round((len(corrections) / fields_count) * 100, 1) if fields_count else 0.0
    resolved_exc = sum(1 for e in exceptions if e.status == "RESOLVED")
    verified_res_rate = round((resolved_exc / len(exceptions)) * 100, 1) if exceptions else 0.0

    # Root cause breakdown
    by_cat: Dict[str, int] = {}
    by_cat_amt: Dict[str, float] = {}
    for e in exceptions:
        by_cat[e.category] = by_cat.get(e.category, 0) + 1
        by_cat_amt[e.category] = by_cat_amt.get(e.category, 0.0) + float(e.disputed_amount)

    # Smart early-payment opportunities
    contracts = {c.id: c for c in db.query(Contract).filter_by(org_id=org_id).all()}
    early_opps = []
    for inv in invoices:
        cnt = contracts.get(inv.contract_id)
        if cnt and Decimal(str(cnt.early_payment_discount_pct)) > 0 and inv.status in ("APPROVED", "RECEIVED"):
            savings = Decimal(str(inv.total_amount)) * (Decimal(str(cnt.early_payment_discount_pct)) / Decimal("100.00"))
            early_opps.append({
                "invoice_id": inv.id,
                "invoice_number": inv.invoice_number,
                "total_amount": str(inv.total_amount),
                "discount_pct": str(cnt.early_payment_discount_pct),
                "early_days": cnt.early_payment_days,
                "potential_savings": str(round(savings, 2)),
            })

    # Impact forecast
    today = dt.date.today()
    urgent_due = sum(1 for inv in invoices if (inv.due_date - today).days <= 10 and inv.payment_status != "PAID")

    return {
        "metrics": {
            "invoices_processed": len(invoices),
            "total_invoice_value": str(total_value),
            "exceptions_detected": len(exceptions),
            "duplicate_invoice_warnings": dup_warnings,
            "high_risk_cases": high_risk_cases,
            "amount_on_hold": str(on_hold_amount),
            "potential_duplicate_exposure": str(dup_exposure),
            "repeated_vendor_issues": repeated_vendor_issues,
            "avg_investigation_time_ms": avg_time_ms,
            "memory_assisted_investigations": mem_assisted,
            "human_correction_rate_pct": human_corr_rate,
            "verified_resolution_rate_pct": verified_res_rate,
            "pending_approvals": sum(1 for a in approvals if a.status == "PENDING"),
        },
        "root_cause_breakdown": [{"category": k, "count": v, "exposure": round(by_cat_amt[k], 2)} for k, v in by_cat.items()],
        "early_payment_opportunities": early_opps,
        "impact_forecast": {
            "value_on_hold": str(on_hold_amount),
            "urgent_invoices_due_within_10d": urgent_due,
            "open_exceptions": sum(1 for e in exceptions if e.status in ("OPEN", "WAITING_APPROVAL")),
        },
        "recent_runs": [
            {
                "id": r.id,
                "invoice_id": r.invoice_id,
                "mode": r.mode,
                "status": r.status,
                "risk_score": r.risk_score,
                "priority_score": r.priority_score,
                "memory_assisted": r.memory_assisted,
                "summary": r.summary,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in sorted(runs, key=lambda x: x.created_at or dt.datetime.min, reverse=True)[:8]
        ],
    }


@router.get("/documents")
def list_documents(db: Session = Depends(get_db)):
    docs = db.query(DocumentRecord).filter_by(org_id=settings.default_org_id).order_by(DocumentRecord.created_at.desc()).all()
    return [
        {
            "id": d.id,
            "doc_type": d.doc_type,
            "title": d.title,
            "vendor_id": d.vendor_id,
            "mime_type": d.mime_type,
            "page_count": d.page_count,
            "vlm_provider_used": d.vlm_provider_used,
            "prompt_injection_detected": d.prompt_injection_detected,
            "field_count": len(d.extracted_fields),
        }
        for d in docs
    ]


@router.get("/documents/{doc_id}")
def get_document(doc_id: str, db: Session = Depends(get_db)):
    doc = db.query(DocumentRecord).filter_by(id=doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return {
        "id": doc.id,
        "doc_type": doc.doc_type,
        "title": doc.title,
        "vendor_id": doc.vendor_id,
        "mime_type": doc.mime_type,
        "page_count": doc.page_count,
        "raw_text": doc.raw_text,
        "extraction_summary": doc.extraction_summary_json,
        "vlm_provider_used": doc.vlm_provider_used,
        "prompt_injection_detected": doc.prompt_injection_detected,
        "prompt_injection_notes": doc.prompt_injection_notes,
        "fields": [
            {
                "id": f.id,
                "field_name": f.field_name,
                "field_value": f.field_value,
                "page_number": f.page_number,
                "bbox_x": f.bbox_x,
                "bbox_y": f.bbox_y,
                "bbox_w": f.bbox_w,
                "bbox_h": f.bbox_h,
                "location_status": f.location_status,
                "confidence": f.confidence,
                "extraction_method": f.extraction_method,
                "verified_by_human": f.verified_by_human,
                "corrections": [
                    {"id": c.id, "old_value": c.old_value, "new_value": c.new_value, "corrected_by": c.corrected_by, "reason": c.reason}
                    for c in f.corrections
                ],
            }
            for f in doc.extracted_fields
        ],
    }


@router.get("/documents/{doc_id}/file")
def get_document_file(doc_id: str, db: Session = Depends(get_db)):
    doc = db.query(DocumentRecord).filter_by(id=doc_id).first()
    if not doc or not Path(doc.file_path).exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(doc.file_path, media_type=doc.mime_type)


@router.get("/documents/{doc_id}/page/{page_no}.png")
def render_document_page_image(doc_id: str, page_no: int = 1, db: Session = Depends(get_db)):
    """Render PDF page (or return PNG) so the UI can draw exact coordinate-aligned bounding boxes."""
    doc = db.query(DocumentRecord).filter_by(id=doc_id).first()
    if not doc or not Path(doc.file_path).exists():
        raise HTTPException(status_code=404, detail="Document not found")
    p = Path(doc.file_path)
    if doc.mime_type.startswith("image/") or p.suffix.lower() in (".png", ".jpg", ".jpeg"):
        return FileResponse(str(p), media_type=doc.mime_type)
    pdf = fitz.open(str(p))
    idx = max(0, min(page_no - 1, len(pdf) - 1))
    pix = pdf[idx].get_pixmap(dpi=150)
    png_bytes = pix.tobytes("png")
    pdf.close()
    return Response(content=png_bytes, media_type="image/png")


@router.post("/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    doc_type: str = Form("INVOICE"),
    vendor_id: Optional[str] = Form(None),
    title: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    UPLOAD_DOCS_DIR.mkdir(parents=True, exist_ok=True)
    doc_id = f"DOC-UPL-{uuid.uuid4().hex[:8].upper()}"
    safe_name = f"{doc_id}_{Path(file.filename or 'upload.bin').name}"
    dest = UPLOAD_DOCS_DIR / safe_name
    content = await file.read()
    dest.write_bytes(content)

    doc = DocumentRecord(
        id=doc_id,
        org_id=settings.default_org_id,
        vendor_id=vendor_id,
        doc_type=doc_type,
        title=title or file.filename or safe_name,
        file_path=str(dest),
        mime_type=file.content_type or "application/pdf",
    )
    db.add(doc)
    db.commit()
    extraction = document_intelligence_service.process_document(db, doc)
    return {"document": {"id": doc.id, "title": doc.title, "doc_type": doc.doc_type}, "extraction": extraction}


@router.post("/documents/{doc_id}/extract")
def reextract_document(doc_id: str, db: Session = Depends(get_db)):
    doc = db.query(DocumentRecord).filter_by(id=doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return document_intelligence_service.process_document(db, doc)


@router.post("/fields/{field_id}/correct")
def correct_field(field_id: str, payload: FieldCorrectionCreate, db: Session = Depends(get_db)):
    try:
        return document_intelligence_service.apply_field_correction(
            db, field_id=field_id, new_value=payload.new_value, corrected_by=payload.corrected_by, reason=payload.reason
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/invoices")
def list_invoices(db: Session = Depends(get_db)):
    invs = db.query(Invoice).filter_by(org_id=settings.default_org_id).order_by(Invoice.invoice_date.desc()).all()
    vendors = {v.id: v for v in db.query(Vendor).all()}
    runs = db.query(InvestigationRun).all()
    latest_run: Dict[str, InvestigationRun] = {}
    for r in sorted(runs, key=lambda x: x.created_at or dt.datetime.min):
        latest_run[r.invoice_id] = r
    return [
        {
            "id": i.id,
            "invoice_number": i.invoice_number,
            "vendor_id": i.vendor_id,
            "vendor_name": vendors[i.vendor_id].name if i.vendor_id in vendors else i.vendor_id,
            "po_id": i.po_id,
            "grn_id": i.grn_id,
            "contract_id": i.contract_id,
            "document_id": i.document_id,
            "invoice_date": i.invoice_date.isoformat(),
            "due_date": i.due_date.isoformat(),
            "currency": i.currency,
            "total_amount": str(i.total_amount),
            "status": i.status,
            "payment_status": i.payment_status,
            "payment_reference": i.payment_reference,
            "scenario_tag": i.scenario_tag,
            "latest_investigation": (
                {
                    "id": latest_run[i.id].id,
                    "status": latest_run[i.id].status,
                    "risk_score": latest_run[i.id].risk_score,
                    "priority_score": latest_run[i.id].priority_score,
                    "thread_id": latest_run[i.id].thread_id,
                }
                if i.id in latest_run
                else None
            ),
        }
        for i in invs
    ]


@router.get("/invoices/{invoice_id}")
def get_invoice_detail(invoice_id: str, db: Session = Depends(get_db)):
    inv = db.query(Invoice).filter_by(id=invoice_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    vendor = db.query(Vendor).filter_by(id=inv.vendor_id).first()
    po = db.query(PurchaseOrder).filter_by(id=inv.po_id).first() if inv.po_id else None
    grn = db.query(GoodsReceipt).filter_by(id=inv.grn_id).first() if inv.grn_id else None
    contract = db.query(Contract).filter_by(id=inv.contract_id).first() if inv.contract_id else None
    runs = db.query(InvestigationRun).filter_by(invoice_id=inv.id).order_by(InvestigationRun.created_at.desc()).all()
    exceptions = db.query(ExceptionCase).filter_by(invoice_id=inv.id).all()

    doc_ids = [d for d in [inv.document_id, grn.document_id if grn else None, po.document_id if po else None, contract.document_id if contract else None] if d]
    for cd in db.query(DocumentRecord).filter_by(vendor_id=inv.vendor_id, doc_type="CORRESPONDENCE").all():
        doc_ids.append(cd.id)
    docs = [get_document(did, db) for did in dict.fromkeys(doc_ids)]

    return {
        "invoice": {
            "id": inv.id,
            "invoice_number": inv.invoice_number,
            "invoice_date": inv.invoice_date.isoformat(),
            "due_date": inv.due_date.isoformat(),
            "currency": inv.currency,
            "payment_terms": inv.payment_terms,
            "total_amount": str(inv.total_amount),
            "submitted_bank_account_masked": inv.submitted_bank_account_masked,
            "submitted_ifsc": inv.submitted_ifsc,
            "submitted_sender_email": inv.submitted_sender_email,
            "status": inv.status,
            "payment_status": inv.payment_status,
            "payment_reference": inv.payment_reference,
            "scenario_tag": inv.scenario_tag,
            "items": [
                {"sku": it.sku, "description": it.description, "quantity": str(it.quantity), "unit_price": str(it.unit_price), "line_total": str(it.line_total)}
                for it in inv.items
            ],
        },
        "vendor": {
            "id": vendor.id,
            "name": vendor.name,
            "approved_domain": vendor.approved_domain,
            "approved_email": vendor.approved_email,
            "bank_name": vendor.bank_name,
            "bank_account_masked": vendor.bank_account_masked,
            "ifsc_code": vendor.ifsc_code,
            "trusted_contact_name": vendor.trusted_contact_name,
            "trusted_contact_role": vendor.trusted_contact_role,
            "risk_tier": vendor.risk_tier,
        } if vendor else None,
        "po": {"id": po.id, "po_number": po.po_number, "total_amount": str(po.total_amount), "items": [{"sku": it.sku, "ordered_qty": str(it.ordered_qty), "unit_price": str(it.unit_price)} for it in po.items]} if po else None,
        "grn": {"id": grn.id, "grn_number": grn.grn_number, "receiver_remarks": grn.receiver_remarks, "items": [{"sku": it.sku, "received_qty": str(it.received_qty), "accepted_qty": str(it.accepted_qty), "damaged_qty": str(it.damaged_qty)} for it in grn.items]} if grn else None,
        "contract": {"id": contract.id, "contract_number": contract.contract_number, "title": contract.title, "acceptance_policy": contract.acceptance_policy, "pricing_clauses": contract.pricing_clauses_json} if contract else None,
        "documents": docs,
        "exceptions": [
            {"id": e.id, "category": e.category, "severity": e.severity, "title": e.title, "description": e.description, "expected_value": e.expected_value, "actual_value": e.actual_value, "disputed_amount": str(e.disputed_amount), "status": e.status}
            for e in exceptions
        ],
        "investigations": [
            {
                "id": r.id,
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
            }
            for r in runs
        ],
    }


@router.get("/exceptions")
def list_exceptions(db: Session = Depends(get_db)):
    excs = db.query(ExceptionCase).filter_by(org_id=settings.default_org_id).order_by(ExceptionCase.created_at.desc()).all()
    return [
        {
            "id": e.id,
            "invoice_id": e.invoice_id,
            "vendor_id": e.vendor_id,
            "investigation_id": e.investigation_id,
            "category": e.category,
            "severity": e.severity,
            "title": e.title,
            "description": e.description,
            "expected_value": e.expected_value,
            "actual_value": e.actual_value,
            "disputed_amount": str(e.disputed_amount),
            "status": e.status,
            "assigned_role": e.assigned_role,
            "resolved_by": e.resolved_by,
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in excs
    ]


@router.get("/vendors")
def list_vendors(db: Session = Depends(get_db)):
    vendors = db.query(Vendor).filter_by(org_id=settings.default_org_id).all()
    return [
        {
            "id": v.id,
            "name": v.name,
            "vendor_code": v.vendor_code,
            "approved_domain": v.approved_domain,
            "approved_email": v.approved_email,
            "address": v.address,
            "tax_id": v.tax_id,
            "bank_name": v.bank_name,
            "bank_account_masked": v.bank_account_masked,
            "ifsc_code": v.ifsc_code,
            "trusted_contact_name": v.trusted_contact_name,
            "trusted_contact_role": v.trusted_contact_role,
            "trusted_contact_phone_masked": f"******{v.trusted_contact_phone[-4:]}",
            "risk_tier": v.risk_tier,
            "total_spend_ytd": str(v.total_spend_ytd),
            "recurring_exception_count": v.recurring_exception_count,
            "changes": [
                {"id": c.id, "change_type": c.change_type, "old": c.old_value_masked, "new": c.new_value_masked, "authorized": c.authorized, "status": c.authorization_status, "sender_domain": c.sender_domain}
                for c in v.change_history
            ],
        }
        for v in vendors
    ]


@router.get("/contracts")
def list_contracts(db: Session = Depends(get_db)):
    contracts = db.query(Contract).filter_by(org_id=settings.default_org_id).all()
    return [
        {
            "id": c.id,
            "vendor_id": c.vendor_id,
            "contract_number": c.contract_number,
            "title": c.title,
            "effective_date": c.effective_date.isoformat(),
            "expiry_date": c.expiry_date.isoformat(),
            "payment_terms": c.payment_terms,
            "early_payment_discount_pct": str(c.early_payment_discount_pct),
            "early_payment_days": c.early_payment_days,
            "acceptance_policy": c.acceptance_policy,
            "pricing_clauses": c.pricing_clauses_json,
            "document_id": c.document_id,
            "status": c.status,
        }
        for c in contracts
    ]


@router.get("/payments")
def list_payments(db: Session = Depends(get_db)):
    invs = db.query(Invoice).filter_by(org_id=settings.default_org_id).all()
    return [
        {
            "invoice_id": i.id,
            "invoice_number": i.invoice_number,
            "vendor_id": i.vendor_id,
            "total_amount": str(i.total_amount),
            "due_date": i.due_date.isoformat(),
            "invoice_status": i.status,
            "payment_status": i.payment_status,
            "payment_reference": i.payment_reference,
            "scheduled_payment_date": i.scheduled_payment_date.isoformat() if i.scheduled_payment_date else None,
            "bank_masked": i.submitted_bank_account_masked,
        }
        for i in invs
    ]


@router.get("/policies")
def list_policies(db: Session = Depends(get_db)):
    pols = db.query(ApprovalPolicy).filter_by(org_id=settings.default_org_id).order_by(ApprovalPolicy.version.desc()).all()
    open_invs = db.query(Invoice).filter(Invoice.org_id == settings.default_org_id, Invoice.status.notin_(["PAID", "REJECTED"])).all()
    active = next((p for p in pols if p.active), None)
    drift_alerts = []
    if active and len(pols) > 1:
        prev = pols[1]
        for inv in open_invs:
            if Decimal(str(inv.total_amount)) >= active.discrepancy_escalation_threshold:
                drift_alerts.append({
                    "invoice_id": inv.id,
                    "invoice_number": inv.invoice_number,
                    "reason": f"Subject to Policy v{active.version} stricter tolerance ({active.price_variance_tolerance_pct}% vs v{prev.version} {prev.price_variance_tolerance_pct}%).",
                })
    return {
        "policies": [
            {
                "id": p.id,
                "version": p.version,
                "name": p.name,
                "auto_approve_limit": str(p.auto_approve_limit),
                "manager_approval_limit": str(p.manager_approval_limit),
                "cfo_approval_limit": str(p.cfo_approval_limit),
                "discrepancy_escalation_threshold": str(p.discrepancy_escalation_threshold),
                "price_variance_tolerance_pct": str(p.price_variance_tolerance_pct),
                "qty_variance_tolerance_pct": str(p.qty_variance_tolerance_pct),
                "require_voice_for_bank_change": p.require_voice_for_bank_change,
                "active": p.active,
                "effective_from": p.effective_from.isoformat(),
                "notes": p.notes,
            }
            for p in pols
        ],
        "policy_drift_alerts": drift_alerts,
    }


@router.post("/policies")
def create_policy(payload: PolicyCreateRequest, db: Session = Depends(get_db)):
    org_id = settings.default_org_id
    latest = db.query(ApprovalPolicy).filter_by(org_id=org_id).order_by(ApprovalPolicy.version.desc()).first()
    next_ver = (latest.version + 1) if latest else 1
    db.query(ApprovalPolicy).filter_by(org_id=org_id, active=True).update({"active": False})
    pol = ApprovalPolicy(
        id=f"POL-V{next_ver}",
        org_id=org_id,
        version=next_ver,
        name=payload.name,
        auto_approve_limit=payload.auto_approve_limit,
        manager_approval_limit=payload.manager_approval_limit,
        cfo_approval_limit=payload.cfo_approval_limit,
        discrepancy_escalation_threshold=payload.discrepancy_escalation_threshold,
        price_variance_tolerance_pct=payload.price_variance_tolerance_pct,
        qty_variance_tolerance_pct=payload.qty_variance_tolerance_pct,
        require_voice_for_bank_change=payload.require_voice_for_bank_change,
        active=True,
        effective_from=dt.date.today(),
        notes=payload.notes,
    )
    db.add(pol)
    db.add(
        AuditEvent(
            id=f"AUD-{uuid.uuid4().hex[:10].upper()}",
            org_id=org_id,
            entity_type="APPROVAL_POLICY",
            entity_id=pol.id,
            action="POLICY_VERSION_PUBLISHED",
            actor=payload.updated_by,
            actor_role="CFO",
            details_json={"version": next_ver, "name": payload.name},
        )
    )
    db.commit()
    return {"id": pol.id, "version": pol.version, "active": True}


@router.get("/audit-events")
def list_audit_events(db: Session = Depends(get_db)):
    events = db.query(AuditEvent).filter_by(org_id=settings.default_org_id).order_by(AuditEvent.created_at.desc()).limit(100).all()
    return [
        {
            "id": a.id,
            "entity_type": a.entity_type,
            "entity_id": a.entity_id,
            "action": a.action,
            "actor": a.actor,
            "actor_role": a.actor_role,
            "details": a.details_json,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in events
    ]


@router.get("/analytics/evaluation")
def evaluation_metrics(db: Session = Depends(get_db)):
    return compute_evaluation_metrics(db, settings.default_org_id)


@router.get("/analytics/charts")
def analytics_charts(db: Session = Depends(get_db)):
    """Compute real database-backed chart series for dashboards, forensic Benford analysis, and aging."""
    org_id = settings.default_org_id
    vendors = db.query(Vendor).filter_by(org_id=org_id).all()
    invoices = db.query(Invoice).filter_by(org_id=org_id).all()
    exceptions = db.query(ExceptionCase).filter_by(org_id=org_id).all()
    runs = db.query(InvestigationRun).filter_by(org_id=org_id).all()
    memories = db.query(HindsightLocalMemory).filter_by(org_id=org_id).all()

    # 1. Vendor exposure & spend
    disputed_by_vendor: Dict[str, float] = {}
    for ex in exceptions:
        disputed_by_vendor[ex.vendor_id] = disputed_by_vendor.get(ex.vendor_id, 0.0) + float(ex.disputed_amount)

    vendor_exposure = [
        {
            "vendor_id": v.id,
            "name": v.name.split()[0] + (" " + v.name.split()[1] if len(v.name.split()) > 1 else ""),
            "spend_lakhs": round(float(v.total_spend_ytd) / 100000.0, 2),
            "disputed_lakhs": round(disputed_by_vendor.get(v.id, 0.0) / 100000.0, 2),
            "recurring_issues": v.recurring_exception_count,
            "risk_tier": v.risk_tier,
        }
        for v in vendors
    ]

    # 2. Severity distribution
    sev_counts: Dict[str, Dict[str, Any]] = {
        s: {"severity": s, "count": 0, "amount": 0.0}
        for s in ("CRITICAL", "HIGH", "MEDIUM", "LOW")
    }
    for ex in exceptions:
        s = ex.severity if ex.severity in sev_counts else "MEDIUM"
        sev_counts[s]["count"] += 1
        sev_counts[s]["amount"] = round(sev_counts[s]["amount"] + float(ex.disputed_amount), 2)
    severity_distribution = [v for v in sev_counts.values() if v["count"] > 0]

    # 3. Payment aging buckets
    today = dt.date.today()
    aging = {
        "0-7d": {"bucket": "0-7d", "on_hold": 0.0, "scheduled_or_open": 0.0},
        "8-15d": {"bucket": "8-15d", "on_hold": 0.0, "scheduled_or_open": 0.0},
        "16-30d": {"bucket": "16-30d", "on_hold": 0.0, "scheduled_or_open": 0.0},
        "30d+": {"bucket": "30d+", "on_hold": 0.0, "scheduled_or_open": 0.0},
    }
    for inv in invoices:
        days = (inv.due_date - today).days
        b = "0-7d" if days <= 7 else ("8-15d" if days <= 15 else ("16-30d" if days <= 30 else "30d+"))
        amt_l = round(float(inv.total_amount) / 100000.0, 2)
        if inv.payment_status == "ON_HOLD" or inv.status in ("WAITING_APPROVAL", "ON_HOLD", "DISPUTED"):
            aging[b]["on_hold"] = round(aging[b]["on_hold"] + amt_l, 2)
        else:
            aging[b]["scheduled_or_open"] = round(aging[b]["scheduled_or_open"] + amt_l, 2)

    # 4. Risk score histogram
    risk_hist = [
        {"range": "0-25", "count": sum(1 for r in runs if r.risk_score <= 25)},
        {"range": "26-50", "count": sum(1 for r in runs if 26 <= r.risk_score <= 50)},
        {"range": "51-75", "count": sum(1 for r in runs if 51 <= r.risk_score <= 75)},
        {"range": "76-100", "count": sum(1 for r in runs if r.risk_score >= 76)},
    ]

    # 5. Memory vs No-Memory run summary
    no_mem_runs = [r for r in runs if r.mode == "NO_MEMORY" or not r.memory_assisted]
    mem_runs = [r for r in runs if r.memory_assisted]
    memory_impact = [
        {
            "cohort": "No Memory",
            "runs": len(no_mem_runs),
            "avg_risk": round(sum(r.risk_score for r in no_mem_runs) / len(no_mem_runs), 1) if no_mem_runs else 0,
            "avg_ms": int(sum(r.duration_ms for r in no_mem_runs) / len(no_mem_runs)) if no_mem_runs else 0,
        },
        {
            "cohort": "Hindsight Memory",
            "runs": len(mem_runs),
            "avg_risk": round(sum(r.risk_score for r in mem_runs) / len(mem_runs), 1) if mem_runs else 0,
            "avg_ms": int(sum(r.duration_ms for r in mem_runs) / len(mem_runs)) if mem_runs else 0,
        },
    ]

    # 6. Benford's Law first-digit anomaly distribution across all invoices
    digit_counts = {str(d): 0 for d in range(1, 10)}
    total_inv = 0
    for inv in invoices:
        s = str(inv.total_amount).lstrip("0.")
        if s and s[0] in digit_counts:
            digit_counts[s[0]] += 1
            total_inv += 1
    benford_distribution = [
        {
            "digit": str(d),
            "expected_pct": round(math.log10(1 + 1 / d) * 100, 1),
            "observed_pct": round((digit_counts[str(d)] / total_inv) * 100, 1) if total_inv else 0.0,
            "count": digit_counts[str(d)],
        }
        for d in range(1, 10)
    ]

    # 7. Memory bank distribution
    mem_by_bank: Dict[str, int] = {}
    for m in memories:
        short_b = m.bank_id.replace(f"{org_id}-", "")
        mem_by_bank[short_b] = mem_by_bank.get(short_b, 0) + 1

    return {
        "vendor_exposure": vendor_exposure,
        "severity_distribution": severity_distribution,
        "invoice_aging": list(aging.values()),
        "risk_histogram": risk_hist,
        "memory_impact": memory_impact,
        "benford_distribution": benford_distribution,
        "memory_banks_chart": [{"bank": k, "entries": v} for k, v in mem_by_bank.items()],
    }


@router.get("/investigations/{run_id}/dossier")
def export_forensic_dossier(run_id: str, db: Session = Depends(get_db)):
    """Return a complete, audit-ready Forensic Dossier for download or executive review."""
    run = db.query(InvestigationRun).filter_by(id=run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Investigation run not found")
    inv = db.query(Invoice).filter_by(id=run.invoice_id).first()
    vendor = db.query(Vendor).filter_by(id=inv.vendor_id).first() if inv else None
    approvals = db.query(HumanApprovalRequest).filter_by(investigation_id=run.id).all()
    exceptions = db.query(ExceptionCase).filter_by(investigation_id=run.id).all()
    audits = db.query(AuditEvent).filter_by(entity_id=run.id).all()
    return {
        "dossier_version": "2.0",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "investigation": {
            "id": run.id,
            "thread_id": run.thread_id,
            "mode": run.mode,
            "status": run.status,
            "risk_score": run.risk_score,
            "priority_score": run.priority_score,
            "priority_explanation": run.priority_explanation,
            "summary": run.summary,
            "duration_ms": run.duration_ms,
        },
        "invoice": {
            "id": inv.id,
            "invoice_number": inv.invoice_number,
            "total_amount": str(inv.total_amount),
            "status": inv.status,
            "payment_status": inv.payment_status,
        } if inv else None,
        "vendor": {
            "id": vendor.id,
            "name": vendor.name,
            "approved_domain": vendor.approved_domain,
            "bank_account_masked": vendor.bank_account_masked,
        } if vendor else None,
        "contradictions": run.contradictions_json,
        "validation_result": run.validation_result_json,
        "resolution_proposal": run.resolution_proposal_json,
        "forensic_chain": run.forensic_chain_json,
        "hindsight_events": run.hindsight_events_json,
        "graph_findings": run.graph_findings_json,
        "mcp_trace": run.mcp_trace_json,
        "exceptions": [{"id": e.id, "category": e.category, "severity": e.severity, "disputed_amount": str(e.disputed_amount), "status": e.status} for e in exceptions],
        "human_approvals": [{"id": a.id, "status": a.status, "required_role": a.required_role, "decision_by": a.decision_by, "decision_comment": a.decision_comment} for a in approvals],
        "audit_events": [{"id": au.id, "action": au.action, "actor": au.actor, "created_at": au.created_at.isoformat() if au.created_at else None} for au in audits],
    }


@router.post("/tts/speak")
def synthesize_female_tts(text: str = Body(..., embed=True)):
    """Synthesize clear female voice narration (.wav) via Windows SpeechSynthesizer and cache by text hash."""
    clean_text = (text or "").strip()
    if not clean_text:
        raise HTTPException(status_code=400, detail="Text is required")
    cache_dir = DATA_DIR / "tts_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(clean_text.encode("utf-8")).hexdigest()[:24]
    wav_path = cache_dir / f"{digest}.wav"

    if not wav_path.exists():
        b64_text = base64.b64encode(clean_text.encode("utf-8")).decode("ascii")
        ps_script = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$fem = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Gender -eq 'Female' } | Select-Object -First 1; "
            "if ($fem) { $s.SelectVoice($fem.VoiceInfo.Name) }; "
            "$s.Rate = 0; "
            f"$txt = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String('{b64_text}')); "
            f"$s.SetOutputToWaveFile('{str(wav_path)}'); "
            "$s.Speak($txt); "
            "$s.Dispose();"
        )
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode != 0 or not wav_path.exists():
            raise HTTPException(status_code=500, detail=f"TTS synthesis failed: {proc.stderr}")

    return Response(content=wav_path.read_bytes(), media_type="audio/wav")
