import datetime as dt
import json
import uuid
from decimal import Decimal
from typing import Any, Dict, List, Optional

try:
    from mcp.server import MCPServer as FastMCP
except ImportError:
    from mcp.server.fastmcp import FastMCP
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import db_session, init_db
from backend.models import (
    ApprovalPolicy,
    AuditEvent,
    Contract,
    EmailMessage,
    ExceptionCase,
    GoodsReceipt,
    HumanApprovalRequest,
    Invoice,
    PurchaseOrder,
    Vendor,
    VendorChangeHistory,
)

mcp = FastMCP("APGuardianERPServer")

READ_ROLES = {"AP_ANALYST", "AP_MANAGER", "CFO", "AUDITOR", "SYSTEM_AGENT"}
PROPOSE_ROLES = {"AP_ANALYST", "AP_MANAGER", "CFO", "SYSTEM_AGENT"}
APPROVER_ROLES = {"AP_MANAGER", "CFO"}


def _json_default(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, (dt.date, dt.datetime)):
        return obj.isoformat()
    return str(obj)


def _dumps(data: Any) -> str:
    return json.dumps(data, default=_json_default)


def _audit(db: Session, org_id: str, entity_type: str, entity_id: str, action: str, actor: str, role: str, details: Dict[str, Any]) -> None:
    db.add(
        AuditEvent(
            id=f"AUD-{uuid.uuid4().hex[:10].upper()}",
            org_id=org_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            actor=actor,
            actor_role=role,
            details_json=details,
        )
    )


def _require_role(role: str, allowed: set, tool_name: str) -> None:
    if role not in allowed:
        raise PermissionError(f"RBAC denied for role '{role}' on MCP tool '{tool_name}'. Allowed: {sorted(allowed)}")


def _require_org(org_id: str) -> str:
    clean = (org_id or "").strip()
    if not clean:
        raise ValueError("org_id is required for tenant isolation")
    return clean


# ---------------------------------------------------------------------------
# 11 READ TOOLS (Parameterized SQLAlchemy queries, tenant-isolated, audited)
# ---------------------------------------------------------------------------

@mcp.tool()
def get_vendor_details(vendor_id: str, org_id: str = settings.default_org_id, actor_role: str = "SYSTEM_AGENT") -> str:
    """Read verified vendor master profile with masked bank details and trusted contact."""
    _require_role(actor_role, READ_ROLES, "get_vendor_details")
    org_id = _require_org(org_id)
    with db_session() as db:
        v = db.query(Vendor).filter(Vendor.id == vendor_id, Vendor.org_id == org_id).first()
        if not v:
            return _dumps({"error": "Vendor not found", "vendor_id": vendor_id})
        _audit(db, org_id, "VENDOR", v.id, "MCP_READ_VENDOR_DETAILS", "MCP_TOOL", actor_role, {"tool": "get_vendor_details"})
        return _dumps({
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
            "trusted_contact_phone": v.trusted_contact_phone,
            "trusted_contact_email": v.trusted_contact_email,
            "risk_tier": v.risk_tier,
            "recurring_exception_count": v.recurring_exception_count,
        })


@mcp.tool()
def get_vendor_history(vendor_id: str, org_id: str = settings.default_org_id, actor_role: str = "SYSTEM_AGENT") -> str:
    """Read vendor historical invoices, spend summary, and exception counts."""
    _require_role(actor_role, READ_ROLES, "get_vendor_history")
    org_id = _require_org(org_id)
    with db_session() as db:
        v = db.query(Vendor).filter(Vendor.id == vendor_id, Vendor.org_id == org_id).first()
        if not v:
            return _dumps({"error": "Vendor not found"})
        invs = db.query(Invoice).filter(Invoice.vendor_id == vendor_id, Invoice.org_id == org_id).order_by(Invoice.invoice_date.desc()).all()
        excs = db.query(ExceptionCase).filter(ExceptionCase.vendor_id == vendor_id, ExceptionCase.org_id == org_id).all()
        return _dumps({
            "vendor_id": v.id,
            "vendor_name": v.name,
            "total_spend_ytd": v.total_spend_ytd,
            "recurring_exception_count": v.recurring_exception_count,
            "invoice_count": len(invs),
            "invoices": [{"id": i.id, "invoice_number": i.invoice_number, "total_amount": i.total_amount, "status": i.status, "invoice_date": i.invoice_date} for i in invs],
            "past_exceptions": [{"id": e.id, "category": e.category, "severity": e.severity, "status": e.status, "disputed_amount": e.disputed_amount} for e in excs],
        })


@mcp.tool()
def get_purchase_order(po_id: str, org_id: str = settings.default_org_id, actor_role: str = "SYSTEM_AGENT") -> str:
    """Read purchase order header by PO ID or PO number."""
    _require_role(actor_role, READ_ROLES, "get_purchase_order")
    org_id = _require_org(org_id)
    with db_session() as db:
        po = db.query(PurchaseOrder).filter((PurchaseOrder.id == po_id) | (PurchaseOrder.po_number == po_id), PurchaseOrder.org_id == org_id).first()
        if not po:
            return _dumps({"error": "Purchase order not found", "po_id": po_id})
        return _dumps({
            "id": po.id,
            "po_number": po.po_number,
            "vendor_id": po.vendor_id,
            "contract_id": po.contract_id,
            "project_code": po.project_code,
            "department": po.department,
            "currency": po.currency,
            "total_amount": po.total_amount,
            "order_date": po.order_date,
            "status": po.status,
        })


@mcp.tool()
def get_purchase_order_items(po_id: str, org_id: str = settings.default_org_id, actor_role: str = "SYSTEM_AGENT") -> str:
    """Read line items for a Purchase Order."""
    _require_role(actor_role, READ_ROLES, "get_purchase_order_items")
    org_id = _require_org(org_id)
    with db_session() as db:
        po = db.query(PurchaseOrder).filter((PurchaseOrder.id == po_id) | (PurchaseOrder.po_number == po_id), PurchaseOrder.org_id == org_id).first()
        if not po:
            return _dumps({"error": "Purchase order not found", "items": []})
        return _dumps({
            "po_id": po.id,
            "items": [
                {"id": it.id, "sku": it.sku, "description": it.description, "ordered_qty": it.ordered_qty, "unit_price": it.unit_price, "line_total": it.line_total}
                for it in po.items
            ],
        })


@mcp.tool()
def get_goods_receipt(grn_or_po_id: str, org_id: str = settings.default_org_id, actor_role: str = "SYSTEM_AGENT") -> str:
    """Read Goods Receipt Note (GRN) and line-level accepted/damaged quantities."""
    _require_role(actor_role, READ_ROLES, "get_goods_receipt")
    org_id = _require_org(org_id)
    with db_session() as db:
        grn = db.query(GoodsReceipt).filter(
            (GoodsReceipt.id == grn_or_po_id) | (GoodsReceipt.grn_number == grn_or_po_id) | (GoodsReceipt.po_id == grn_or_po_id),
            GoodsReceipt.org_id == org_id,
        ).first()
        if not grn:
            return _dumps({"error": "Goods receipt not found", "grn_or_po_id": grn_or_po_id})
        return _dumps({
            "id": grn.id,
            "grn_number": grn.grn_number,
            "po_id": grn.po_id,
            "delivery_date": grn.delivery_date,
            "receiver_name": grn.receiver_name,
            "receiver_remarks": grn.receiver_remarks,
            "signature_present": grn.signature_present,
            "document_id": grn.document_id,
            "items": [
                {
                    "sku": it.sku,
                    "description": it.description,
                    "received_qty": it.received_qty,
                    "accepted_qty": it.accepted_qty,
                    "rejected_qty": it.rejected_qty,
                    "damaged_qty": it.damaged_qty,
                }
                for it in grn.items
            ],
        })


@mcp.tool()
def get_contract_terms(vendor_id: str, org_id: str = settings.default_org_id, actor_role: str = "SYSTEM_AGENT") -> str:
    """Read active vendor contract pricing clauses, acceptance policy, and discount terms."""
    _require_role(actor_role, READ_ROLES, "get_contract_terms")
    org_id = _require_org(org_id)
    with db_session() as db:
        contracts = db.query(Contract).filter(Contract.vendor_id == vendor_id, Contract.org_id == org_id).all()
        return _dumps({
            "vendor_id": vendor_id,
            "contracts": [
                {
                    "id": c.id,
                    "contract_number": c.contract_number,
                    "title": c.title,
                    "effective_date": c.effective_date,
                    "expiry_date": c.expiry_date,
                    "payment_terms": c.payment_terms,
                    "early_payment_discount_pct": c.early_payment_discount_pct,
                    "early_payment_days": c.early_payment_days,
                    "acceptance_policy": c.acceptance_policy,
                    "pricing_clauses": c.pricing_clauses_json,
                    "status": c.status,
                }
                for c in contracts
            ],
        })


@mcp.tool()
def get_invoice_history(vendor_id: str, org_id: str = settings.default_org_id, actor_role: str = "SYSTEM_AGENT") -> str:
    """Read all invoices for a vendor to inspect patterns, duplicates, or splitting."""
    _require_role(actor_role, READ_ROLES, "get_invoice_history")
    org_id = _require_org(org_id)
    with db_session() as db:
        invs = db.query(Invoice).filter(Invoice.vendor_id == vendor_id, Invoice.org_id == org_id).order_by(Invoice.invoice_date.desc()).all()
        return _dumps({
            "vendor_id": vendor_id,
            "invoices": [
                {
                    "id": i.id,
                    "invoice_number": i.invoice_number,
                    "po_id": i.po_id,
                    "invoice_date": i.invoice_date,
                    "due_date": i.due_date,
                    "total_amount": i.total_amount,
                    "status": i.status,
                    "payment_status": i.payment_status,
                }
                for i in invs
            ],
        })


@mcp.tool()
def get_payment_status(invoice_id: str, org_id: str = settings.default_org_id, actor_role: str = "SYSTEM_AGENT") -> str:
    """Read payment status and remittance metadata for an invoice."""
    _require_role(actor_role, READ_ROLES, "get_payment_status")
    org_id = _require_org(org_id)
    with db_session() as db:
        inv = db.query(Invoice).filter(Invoice.id == invoice_id, Invoice.org_id == org_id).first()
        if not inv:
            return _dumps({"error": "Invoice not found"})
        return _dumps({
            "invoice_id": inv.id,
            "invoice_number": inv.invoice_number,
            "status": inv.status,
            "payment_status": inv.payment_status,
            "payment_reference": inv.payment_reference,
            "scheduled_payment_date": inv.scheduled_payment_date,
            "submitted_bank_account_masked": inv.submitted_bank_account_masked,
            "submitted_ifsc": inv.submitted_ifsc,
        })


@mcp.tool()
def get_approval_policy(org_id: str = settings.default_org_id, actor_role: str = "SYSTEM_AGENT") -> str:
    """Read the currently active versioned AP approval policy."""
    _require_role(actor_role, READ_ROLES, "get_approval_policy")
    org_id = _require_org(org_id)
    with db_session() as db:
        pol = db.query(ApprovalPolicy).filter(ApprovalPolicy.org_id == org_id, ApprovalPolicy.active == True).order_by(ApprovalPolicy.version.desc()).first()  # noqa: E712
        if not pol:
            return _dumps({"error": "No active policy"})
        return _dumps({
            "id": pol.id,
            "version": pol.version,
            "name": pol.name,
            "auto_approve_limit": pol.auto_approve_limit,
            "manager_approval_limit": pol.manager_approval_limit,
            "cfo_approval_limit": pol.cfo_approval_limit,
            "discrepancy_escalation_threshold": pol.discrepancy_escalation_threshold,
            "price_variance_tolerance_pct": pol.price_variance_tolerance_pct,
            "qty_variance_tolerance_pct": pol.qty_variance_tolerance_pct,
            "require_voice_for_bank_change": pol.require_voice_for_bank_change,
            "effective_from": pol.effective_from,
        })


@mcp.tool()
def get_vendor_change_history(vendor_id: str, org_id: str = settings.default_org_id, actor_role: str = "SYSTEM_AGENT") -> str:
    """Read vendor bank account and contact change authorization history."""
    _require_role(actor_role, READ_ROLES, "get_vendor_change_history")
    org_id = _require_org(org_id)
    with db_session() as db:
        changes = db.query(VendorChangeHistory).filter(VendorChangeHistory.vendor_id == vendor_id, VendorChangeHistory.org_id == org_id).all()
        return _dumps({
            "vendor_id": vendor_id,
            "changes": [
                {
                    "id": c.id,
                    "change_type": c.change_type,
                    "old_value_masked": c.old_value_masked,
                    "new_value_masked": c.new_value_masked,
                    "requested_via": c.requested_via,
                    "sender_domain": c.sender_domain,
                    "authorized": c.authorized,
                    "authorization_status": c.authorization_status,
                    "notes": c.notes,
                }
                for c in changes
            ],
        })


@mcp.tool()
def search_similar_transactions(vendor_id: str, amount: str, org_id: str = settings.default_org_id, actor_role: str = "SYSTEM_AGENT") -> str:
    """Search invoices with close amounts (within +/- 15%) across the organization."""
    _require_role(actor_role, READ_ROLES, "search_similar_transactions")
    org_id = _require_org(org_id)
    target = Decimal(str(amount))
    low = target * Decimal("0.85")
    high = target * Decimal("1.15")
    with db_session() as db:
        matches = db.query(Invoice).filter(Invoice.org_id == org_id, Invoice.total_amount >= low, Invoice.total_amount <= high).all()
        return _dumps({
            "query_vendor_id": vendor_id,
            "query_amount": target,
            "matches": [
                {"id": m.id, "invoice_number": m.invoice_number, "vendor_id": m.vendor_id, "total_amount": m.total_amount, "invoice_date": m.invoice_date, "status": m.status}
                for m in matches
            ],
        })


# ---------------------------------------------------------------------------
# 6 CONTROLLED ACTION TOOLS (RBAC + explicit human authorization gates)
# ---------------------------------------------------------------------------

@mcp.tool()
def create_exception_case(
    invoice_id: str,
    vendor_id: str,
    category: str,
    severity: str,
    title: str,
    description: str,
    disputed_amount: str = "0.00",
    expected_value: str = "",
    actual_value: str = "",
    investigation_id: str = "",
    org_id: str = settings.default_org_id,
    actor_role: str = "SYSTEM_AGENT",
) -> str:
    """Create a structured AP exception case for investigation and human review."""
    _require_role(actor_role, PROPOSE_ROLES, "create_exception_case")
    org_id = _require_org(org_id)
    with db_session() as db:
        exc_id = f"EXC-{uuid.uuid4().hex[:8].upper()}"
        exc = ExceptionCase(
            id=exc_id,
            org_id=org_id,
            invoice_id=invoice_id,
            investigation_id=investigation_id or None,
            vendor_id=vendor_id,
            category=category,
            severity=severity,
            title=title[:250],
            description=description,
            expected_value=expected_value[:250],
            actual_value=actual_value[:250],
            disputed_amount=Decimal(str(disputed_amount)),
            status="WAITING_APPROVAL",
            assigned_role="CFO" if severity == "CRITICAL" else "AP_MANAGER",
        )
        db.add(exc)
        _audit(db, org_id, "EXCEPTION", exc_id, "MCP_CREATE_EXCEPTION_CASE", "MCP_TOOL", actor_role, {"invoice_id": invoice_id, "category": category, "disputed_amount": disputed_amount})
        return _dumps({"exception_id": exc_id, "status": exc.status, "assigned_role": exc.assigned_role})


@mcp.tool()
def request_human_review(
    investigation_id: str,
    invoice_id: str,
    thread_id: str,
    required_role: str,
    reason: str,
    disputed_amount: str = "0.00",
    proposed_action_json: str = "{}",
    exception_id: str = "",
    org_id: str = settings.default_org_id,
    actor_role: str = "SYSTEM_AGENT",
) -> str:
    """Create a human approval request blocking sensitive financial actions until authorized."""
    _require_role(actor_role, PROPOSE_ROLES, "request_human_review")
    org_id = _require_org(org_id)
    with db_session() as db:
        req_id = f"APR-{uuid.uuid4().hex[:8].upper()}"
        req = HumanApprovalRequest(
            id=req_id,
            org_id=org_id,
            investigation_id=investigation_id,
            exception_id=exception_id or None,
            invoice_id=invoice_id,
            thread_id=thread_id,
            required_role=required_role,
            reason=reason,
            disputed_amount=Decimal(str(disputed_amount)),
            proposed_action_json=json.loads(proposed_action_json or "{}"),
            status="PENDING",
        )
        db.add(req)
        _audit(db, org_id, "APPROVAL_REQUEST", req_id, "MCP_REQUEST_HUMAN_REVIEW", "MCP_TOOL", actor_role, {"required_role": required_role, "invoice_id": invoice_id})
        return _dumps({"approval_request_id": req_id, "status": "PENDING", "required_role": required_role})


@mcp.tool()
def draft_vendor_email(
    vendor_id: str,
    invoice_id: str,
    investigation_id: str,
    recipient_email: str,
    subject: str,
    body: str,
    org_id: str = settings.default_org_id,
    actor_role: str = "SYSTEM_AGENT",
) -> str:
    """Draft a vendor clarification email in PENDING_APPROVAL state (never sent automatically)."""
    _require_role(actor_role, PROPOSE_ROLES, "draft_vendor_email")
    org_id = _require_org(org_id)
    with db_session() as db:
        msg_id = f"EML-{uuid.uuid4().hex[:8].upper()}"
        msg = EmailMessage(
            id=msg_id,
            org_id=org_id,
            vendor_id=vendor_id,
            invoice_id=invoice_id,
            investigation_id=investigation_id or None,
            direction="OUTBOUND_DRAFT",
            sender_email=settings.email_from,
            sender_domain=settings.email_from.split("@")[-1],
            recipient_email=recipient_email,
            subject=subject,
            body=body,
            approval_status="PENDING_APPROVAL",
        )
        db.add(msg)
        _audit(db, org_id, "EMAIL", msg_id, "MCP_DRAFT_VENDOR_EMAIL", "MCP_TOOL", actor_role, {"recipient_email": recipient_email, "approval_status": "PENDING_APPROVAL"})
        return _dumps({"email_id": msg_id, "approval_status": "PENDING_APPROVAL", "recipient_email": recipient_email})


@mcp.tool()
def submit_verified_invoice_correction(
    invoice_id: str,
    corrected_total_amount: str,
    human_authorization_id: str,
    reviewer: str,
    org_id: str = settings.default_org_id,
    actor_role: str = "AP_MANAGER",
) -> str:
    """Apply a verified invoice amount correction ONLY when backed by an APPROVED HumanApprovalRequest."""
    _require_role(actor_role, APPROVER_ROLES, "submit_verified_invoice_correction")
    org_id = _require_org(org_id)
    with db_session() as db:
        auth = db.query(HumanApprovalRequest).filter_by(id=human_authorization_id, org_id=org_id).first()
        if not auth or auth.status != "APPROVED":
            raise PermissionError("Explicit APPROVED HumanApprovalRequest required before modifying invoice records.")
        inv = db.query(Invoice).filter_by(id=invoice_id, org_id=org_id).first()
        if not inv:
            return _dumps({"error": "Invoice not found"})
        old_total = str(inv.total_amount)
        inv.total_amount = Decimal(str(corrected_total_amount))
        inv.subtotal_amount = Decimal(str(corrected_total_amount))
        inv.status = "APPROVED"
        _audit(db, org_id, "INVOICE", inv.id, "MCP_VERIFIED_INVOICE_CORRECTION", reviewer, actor_role, {"old_total": old_total, "new_total": corrected_total_amount, "authorization_id": human_authorization_id})
        return _dumps({"invoice_id": inv.id, "old_total": old_total, "corrected_total": corrected_total_amount, "status": inv.status})


@mcp.tool()
def record_reviewer_decision(
    approval_request_id: str,
    decision: str,
    reviewer: str,
    comment: str = "",
    org_id: str = settings.default_org_id,
    actor_role: str = "AP_MANAGER",
) -> str:
    """Record an authorized human reviewer's decision on a HumanApprovalRequest."""
    _require_role(actor_role, {"AP_ANALYST", "AP_MANAGER", "CFO"}, "record_reviewer_decision")
    org_id = _require_org(org_id)
    with db_session() as db:
        req = db.query(HumanApprovalRequest).filter_by(id=approval_request_id, org_id=org_id).first()
        if not req:
            return _dumps({"error": "Approval request not found"})
        req.status = decision
        req.decision_by = reviewer
        req.decision_role = actor_role
        req.decision_comment = comment
        req.decided_at = dt.datetime.now(dt.timezone.utc)
        _audit(db, org_id, "APPROVAL_REQUEST", req.id, "MCP_RECORD_REVIEWER_DECISION", reviewer, actor_role, {"decision": decision, "comment": comment})
        return _dumps({"approval_request_id": req.id, "status": req.status, "decision_by": reviewer})


@mcp.tool()
def prepare_payment_adjustment(
    invoice_id: str,
    recommended_payable_amount: str,
    disputed_hold_amount: str,
    human_authorization_id: str,
    reviewer: str,
    org_id: str = settings.default_org_id,
    actor_role: str = "AP_MANAGER",
) -> str:
    """Prepare a partial-payment / debit-hold recommendation (never executes fund transfer)."""
    _require_role(actor_role, APPROVER_ROLES, "prepare_payment_adjustment")
    org_id = _require_org(org_id)
    with db_session() as db:
        auth = db.query(HumanApprovalRequest).filter_by(id=human_authorization_id, org_id=org_id).first()
        if not auth or auth.status != "APPROVED":
            raise PermissionError("Explicit APPROVED HumanApprovalRequest required for payment adjustment preparation.")
        inv = db.query(Invoice).filter_by(id=invoice_id, org_id=org_id).first()
        if not inv:
            return _dumps({"error": "Invoice not found"})
        inv.payment_status = "PARTIAL_RECOMMENDED" if Decimal(str(disputed_hold_amount)) > 0 else "SCHEDULED"
        inv.status = "APPROVED"
        _audit(
            db,
            org_id,
            "INVOICE",
            inv.id,
            "MCP_PREPARE_PAYMENT_ADJUSTMENT",
            reviewer,
            actor_role,
            {"recommended_payable_amount": recommended_payable_amount, "disputed_hold_amount": disputed_hold_amount, "authorization_id": human_authorization_id, "note": "No funds transferred autonomously"},
        )
        return _dumps({
            "invoice_id": inv.id,
            "payment_status": inv.payment_status,
            "recommended_payable_amount": recommended_payable_amount,
            "disputed_hold_amount": disputed_hold_amount,
            "funds_transferred": False,
        })


@mcp.resource("erp://policy/active")
def resource_active_policy() -> str:
    return get_approval_policy(settings.default_org_id, "SYSTEM_AGENT")


if __name__ == "__main__":
    init_db()
    if settings.mcp_transport == "streamable-http":
        mcp.run(transport="streamable-http")
    else:
        mcp.run(transport="stdio")
