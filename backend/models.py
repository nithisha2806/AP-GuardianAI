import datetime as dt
from decimal import Decimal
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from backend.database import Base


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(String(64), primary_key=True)
    name = Column(String(200), nullable=False)
    default_currency = Column(String(10), default="INR", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Vendor(Base):
    __tablename__ = "vendors"

    id = Column(String(64), primary_key=True)
    org_id = Column(String(64), ForeignKey("organizations.id"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    vendor_code = Column(String(64), nullable=False, unique=True)
    approved_domain = Column(String(255), nullable=False)
    approved_email = Column(String(255), nullable=False)
    address = Column(Text, nullable=False)
    tax_id = Column(String(64), nullable=False)
    bank_name = Column(String(128), nullable=False)
    bank_account_masked = Column(String(64), nullable=False)
    bank_account_fingerprint = Column(String(128), nullable=False)
    ifsc_code = Column(String(32), nullable=False)
    trusted_contact_name = Column(String(128), nullable=False)
    trusted_contact_role = Column(String(128), nullable=False)
    trusted_contact_phone = Column(String(64), nullable=False)
    trusted_contact_email = Column(String(255), nullable=False)
    risk_tier = Column(String(32), default="LOW", nullable=False)
    total_spend_ytd = Column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    recurring_exception_count = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    change_history = relationship("VendorChangeHistory", back_populates="vendor", cascade="all, delete-orphan")


class VendorChangeHistory(Base):
    __tablename__ = "vendor_change_history"

    id = Column(String(64), primary_key=True)
    vendor_id = Column(String(64), ForeignKey("vendors.id"), nullable=False, index=True)
    org_id = Column(String(64), nullable=False, index=True)
    change_type = Column(String(64), nullable=False)  # BANK_ACCOUNT | EMAIL_DOMAIN | CONTACT | TAX_ID
    old_value_masked = Column(String(255), nullable=False)
    new_value_masked = Column(String(255), nullable=False)
    requested_via = Column(String(128), nullable=False)
    sender_domain = Column(String(255), nullable=True)
    authorized = Column(Boolean, default=False, nullable=False)
    authorization_status = Column(String(64), default="PENDING_VERIFICATION", nullable=False)
    verified_by = Column(String(128), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    vendor = relationship("Vendor", back_populates="change_history")


class DocumentRecord(Base):
    __tablename__ = "documents"

    id = Column(String(64), primary_key=True)
    org_id = Column(String(64), nullable=False, index=True)
    vendor_id = Column(String(64), ForeignKey("vendors.id"), nullable=True, index=True)
    doc_type = Column(String(64), nullable=False)  # INVOICE | GRN | PO | CONTRACT | CREDIT_NOTE | CORRESPONDENCE
    title = Column(String(255), nullable=False)
    file_path = Column(Text, nullable=False)
    mime_type = Column(String(128), nullable=False)
    page_count = Column(Integer, default=1, nullable=False)
    raw_text = Column(Text, default="", nullable=False)
    extraction_summary_json = Column(JSON, default=dict, nullable=False)
    vlm_provider_used = Column(String(64), default="local_ocr", nullable=False)
    prompt_injection_detected = Column(Boolean, default=False, nullable=False)
    prompt_injection_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    extracted_fields = relationship("ExtractedField", back_populates="document", cascade="all, delete-orphan")


class ExtractedField(Base):
    __tablename__ = "extracted_fields"

    id = Column(String(64), primary_key=True)
    document_id = Column(String(64), ForeignKey("documents.id"), nullable=False, index=True)
    field_name = Column(String(128), nullable=False)
    field_value = Column(Text, nullable=False)
    page_number = Column(Integer, default=1, nullable=False)
    # Normalized 0..1 coordinates (top-left origin: x, y, width, height)
    bbox_x = Column(Float, nullable=True)
    bbox_y = Column(Float, nullable=True)
    bbox_w = Column(Float, nullable=True)
    bbox_h = Column(Float, nullable=True)
    location_status = Column(String(64), default="VERIFIED_COORDINATES", nullable=False)  # VERIFIED_COORDINATES | REQUIRES_MANUAL_REVIEW
    confidence = Column(Float, default=0.95, nullable=False)
    extraction_method = Column(String(64), default="docling_pymupdf", nullable=False)
    verified_by_human = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    document = relationship("DocumentRecord", back_populates="extracted_fields")
    corrections = relationship("FieldCorrection", back_populates="extracted_field", cascade="all, delete-orphan")


class FieldCorrection(Base):
    __tablename__ = "field_corrections"

    id = Column(String(64), primary_key=True)
    extracted_field_id = Column(String(64), ForeignKey("extracted_fields.id"), nullable=False, index=True)
    document_id = Column(String(64), nullable=False, index=True)
    old_value = Column(Text, nullable=False)
    new_value = Column(Text, nullable=False)
    corrected_by = Column(String(128), nullable=False)
    reason = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    extracted_field = relationship("ExtractedField", back_populates="corrections")


class Contract(Base):
    __tablename__ = "contracts"

    id = Column(String(64), primary_key=True)
    org_id = Column(String(64), nullable=False, index=True)
    vendor_id = Column(String(64), ForeignKey("vendors.id"), nullable=False, index=True)
    contract_number = Column(String(64), nullable=False, unique=True)
    title = Column(String(255), nullable=False)
    effective_date = Column(Date, nullable=False)
    expiry_date = Column(Date, nullable=False)
    currency = Column(String(10), default="INR", nullable=False)
    payment_terms = Column(String(64), default="Net 30", nullable=False)
    early_payment_discount_pct = Column(Numeric(5, 2), default=Decimal("0.00"), nullable=False)
    early_payment_days = Column(Integer, default=10, nullable=False)
    acceptance_policy = Column(Text, nullable=False)
    pricing_clauses_json = Column(JSON, default=list, nullable=False)
    document_id = Column(String(64), ForeignKey("documents.id"), nullable=True)
    status = Column(String(32), default="ACTIVE", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id = Column(String(64), primary_key=True)
    org_id = Column(String(64), nullable=False, index=True)
    vendor_id = Column(String(64), ForeignKey("vendors.id"), nullable=False, index=True)
    contract_id = Column(String(64), ForeignKey("contracts.id"), nullable=True)
    po_number = Column(String(64), nullable=False, unique=True)
    project_code = Column(String(64), nullable=False)
    department = Column(String(128), nullable=False)
    currency = Column(String(10), default="INR", nullable=False)
    total_amount = Column(Numeric(14, 2), nullable=False)
    order_date = Column(Date, nullable=False)
    status = Column(String(32), default="ISSUED", nullable=False)
    document_id = Column(String(64), ForeignKey("documents.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    items = relationship("PurchaseOrderItem", back_populates="purchase_order", cascade="all, delete-orphan")


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"

    id = Column(String(64), primary_key=True)
    po_id = Column(String(64), ForeignKey("purchase_orders.id"), nullable=False, index=True)
    sku = Column(String(64), nullable=False)
    description = Column(String(255), nullable=False)
    ordered_qty = Column(Numeric(12, 2), nullable=False)
    unit_price = Column(Numeric(14, 2), nullable=False)
    line_total = Column(Numeric(14, 2), nullable=False)

    purchase_order = relationship("PurchaseOrder", back_populates="items")


class GoodsReceipt(Base):
    __tablename__ = "goods_receipts"

    id = Column(String(64), primary_key=True)
    org_id = Column(String(64), nullable=False, index=True)
    po_id = Column(String(64), ForeignKey("purchase_orders.id"), nullable=False, index=True)
    vendor_id = Column(String(64), ForeignKey("vendors.id"), nullable=False, index=True)
    grn_number = Column(String(64), nullable=False, unique=True)
    delivery_date = Column(Date, nullable=False)
    receiver_name = Column(String(128), nullable=False)
    receiver_remarks = Column(Text, default="", nullable=False)
    signature_present = Column(Boolean, default=True, nullable=False)
    document_id = Column(String(64), ForeignKey("documents.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    items = relationship("GoodsReceiptItem", back_populates="goods_receipt", cascade="all, delete-orphan")


class GoodsReceiptItem(Base):
    __tablename__ = "goods_receipt_items"

    id = Column(String(64), primary_key=True)
    grn_id = Column(String(64), ForeignKey("goods_receipts.id"), nullable=False, index=True)
    sku = Column(String(64), nullable=False)
    description = Column(String(255), nullable=False)
    received_qty = Column(Numeric(12, 2), nullable=False)
    accepted_qty = Column(Numeric(12, 2), nullable=False)
    rejected_qty = Column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    damaged_qty = Column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)

    goods_receipt = relationship("GoodsReceipt", back_populates="items")


class Invoice(Base):
    __tablename__ = "invoices"

    id = Column(String(64), primary_key=True)
    org_id = Column(String(64), nullable=False, index=True)
    vendor_id = Column(String(64), ForeignKey("vendors.id"), nullable=False, index=True)
    po_id = Column(String(64), ForeignKey("purchase_orders.id"), nullable=True, index=True)
    contract_id = Column(String(64), ForeignKey("contracts.id"), nullable=True, index=True)
    grn_id = Column(String(64), ForeignKey("goods_receipts.id"), nullable=True, index=True)
    document_id = Column(String(64), ForeignKey("documents.id"), nullable=True)
    invoice_number = Column(String(64), nullable=False, index=True)
    invoice_date = Column(Date, nullable=False)
    due_date = Column(Date, nullable=False)
    currency = Column(String(10), default="INR", nullable=False)
    payment_terms = Column(String(64), default="Net 30", nullable=False)
    subtotal_amount = Column(Numeric(14, 2), nullable=False)
    tax_amount = Column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    discount_amount = Column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    shipping_amount = Column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    total_amount = Column(Numeric(14, 2), nullable=False)
    submitted_bank_account_masked = Column(String(64), nullable=True)
    submitted_ifsc = Column(String(32), nullable=True)
    submitted_sender_email = Column(String(255), nullable=True)
    status = Column(String(64), default="RECEIVED", nullable=False)  # RECEIVED | INVESTIGATING | ON_HOLD | WAITING_APPROVAL | APPROVED | DISPUTED | PAID | REJECTED
    payment_status = Column(String(64), default="NOT_SCHEDULED", nullable=False)  # NOT_SCHEDULED | ON_HOLD | PARTIAL_RECOMMENDED | SCHEDULED | PAID
    payment_reference = Column(String(64), nullable=True)
    scheduled_payment_date = Column(Date, nullable=True)
    paid_at = Column(DateTime(timezone=True), nullable=True)
    scenario_tag = Column(String(64), nullable=True)  # SCENARIO_A | SCENARIO_B | SCENARIO_C | HITL_50K | SPLIT_INVOICE
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    items = relationship("InvoiceLineItem", back_populates="invoice", cascade="all, delete-orphan")


class InvoiceLineItem(Base):
    __tablename__ = "invoice_line_items"

    id = Column(String(64), primary_key=True)
    invoice_id = Column(String(64), ForeignKey("invoices.id"), nullable=False, index=True)
    sku = Column(String(64), nullable=False)
    description = Column(String(255), nullable=False)
    quantity = Column(Numeric(12, 2), nullable=False)
    unit_price = Column(Numeric(14, 2), nullable=False)
    tax_rate = Column(Numeric(5, 2), default=Decimal("0.00"), nullable=False)
    line_total = Column(Numeric(14, 2), nullable=False)

    invoice = relationship("Invoice", back_populates="items")


class ApprovalPolicy(Base):
    __tablename__ = "approval_policies"

    id = Column(String(64), primary_key=True)
    org_id = Column(String(64), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    name = Column(String(200), nullable=False)
    auto_approve_limit = Column(Numeric(14, 2), nullable=False)
    manager_approval_limit = Column(Numeric(14, 2), nullable=False)
    cfo_approval_limit = Column(Numeric(14, 2), nullable=False)
    discrepancy_escalation_threshold = Column(Numeric(14, 2), nullable=False)
    price_variance_tolerance_pct = Column(Numeric(5, 2), nullable=False)
    qty_variance_tolerance_pct = Column(Numeric(5, 2), nullable=False)
    require_voice_for_bank_change = Column(Boolean, default=True, nullable=False)
    active = Column(Boolean, default=True, nullable=False)
    effective_from = Column(Date, nullable=False)
    notes = Column(Text, default="", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class InvestigationRun(Base):
    __tablename__ = "investigation_runs"

    id = Column(String(64), primary_key=True)
    org_id = Column(String(64), nullable=False, index=True)
    invoice_id = Column(String(64), ForeignKey("invoices.id"), nullable=False, index=True)
    thread_id = Column(String(128), nullable=False, unique=True, index=True)
    mode = Column(String(32), default="STANDARD", nullable=False)  # STANDARD | FORENSICS | NO_MEMORY
    status = Column(String(64), default="RUNNING", nullable=False)  # RUNNING | WAITING_HUMAN | COMPLETED | REJECTED
    risk_score = Column(Integer, default=0, nullable=False)
    priority_score = Column(Integer, default=0, nullable=False)
    priority_explanation = Column(Text, default="", nullable=False)
    memory_assisted = Column(Boolean, default=False, nullable=False)
    memory_conflict_detected = Column(Boolean, default=False, nullable=False)
    summary = Column(Text, default="", nullable=False)
    contradictions_json = Column(JSON, default=list, nullable=False)
    validation_result_json = Column(JSON, default=dict, nullable=False)
    resolution_proposal_json = Column(JSON, default=dict, nullable=False)
    timeline_json = Column(JSON, default=list, nullable=False)
    mcp_trace_json = Column(JSON, default=list, nullable=False)
    hindsight_events_json = Column(JSON, default=list, nullable=False)
    graph_findings_json = Column(JSON, default=list, nullable=False)
    forensic_chain_json = Column(JSON, default=list, nullable=False)
    duration_ms = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ExceptionCase(Base):
    __tablename__ = "exception_cases"

    id = Column(String(64), primary_key=True)
    org_id = Column(String(64), nullable=False, index=True)
    invoice_id = Column(String(64), ForeignKey("invoices.id"), nullable=False, index=True)
    investigation_id = Column(String(64), ForeignKey("investigation_runs.id"), nullable=True, index=True)
    vendor_id = Column(String(64), ForeignKey("vendors.id"), nullable=False, index=True)
    category = Column(String(64), nullable=False)  # DAMAGED_GOODS | BEC_IMPERSONATION | BANK_CHANGE | CONTRACT_PRICE_MISMATCH | DUPLICATE_INVOICE | INVOICE_SPLITTING | MISSING_DOC | POLICY_DRIFT
    severity = Column(String(32), nullable=False)  # LOW | MEDIUM | HIGH | CRITICAL
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    expected_value = Column(String(255), nullable=True)
    actual_value = Column(String(255), nullable=True)
    disputed_amount = Column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    status = Column(String(64), default="OPEN", nullable=False)  # OPEN | WAITING_APPROVAL | RESOLVED | ESCALATED | FALSE_POSITIVE | REJECTED
    assigned_role = Column(String(64), default="AP_MANAGER", nullable=False)
    root_cause = Column(Text, default="", nullable=False)
    recommended_action = Column(Text, default="", nullable=False)
    resolution_notes = Column(Text, default="", nullable=False)
    resolved_by = Column(String(128), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class HumanApprovalRequest(Base):
    __tablename__ = "human_approval_requests"

    id = Column(String(64), primary_key=True)
    org_id = Column(String(64), nullable=False, index=True)
    investigation_id = Column(String(64), ForeignKey("investigation_runs.id"), nullable=False, index=True)
    exception_id = Column(String(64), ForeignKey("exception_cases.id"), nullable=True)
    invoice_id = Column(String(64), ForeignKey("invoices.id"), nullable=False)
    thread_id = Column(String(128), nullable=False, index=True)
    required_role = Column(String(64), nullable=False)  # AP_ANALYST | AP_MANAGER | CFO
    reason = Column(Text, nullable=False)
    disputed_amount = Column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    proposed_action_json = Column(JSON, default=dict, nullable=False)
    status = Column(String(64), default="PENDING", nullable=False)  # PENDING | APPROVED | REJECTED | MORE_EVIDENCE | ESCALATED | FALSE_POSITIVE
    decision_by = Column(String(128), nullable=True)
    decision_role = Column(String(64), nullable=True)
    decision_comment = Column(Text, nullable=True)
    decided_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class EmailMessage(Base):
    __tablename__ = "email_messages"

    id = Column(String(64), primary_key=True)
    org_id = Column(String(64), nullable=False, index=True)
    vendor_id = Column(String(64), ForeignKey("vendors.id"), nullable=False, index=True)
    invoice_id = Column(String(64), ForeignKey("invoices.id"), nullable=True, index=True)
    investigation_id = Column(String(64), ForeignKey("investigation_runs.id"), nullable=True)
    direction = Column(String(32), nullable=False)  # OUTBOUND_DRAFT | OUTBOUND_SENT | INBOUND_REPLY | INBOUND_SUSPICIOUS
    sender_email = Column(String(255), nullable=False)
    sender_domain = Column(String(255), nullable=False)
    recipient_email = Column(String(255), nullable=False)
    subject = Column(String(255), nullable=False)
    body = Column(Text, nullable=False)
    extracted_reply_json = Column(JSON, default=dict, nullable=False)
    bec_flags_json = Column(JSON, default=list, nullable=False)
    approval_status = Column(String(32), default="PENDING_APPROVAL", nullable=False)  # PENDING_APPROVAL | APPROVED_AND_SENT | INGESTED
    approved_by = Column(String(128), nullable=True)
    sent_via = Column(String(64), nullable=True)
    external_message_id = Column(String(128), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class VoiceVerificationCall(Base):
    __tablename__ = "voice_verification_calls"

    id = Column(String(64), primary_key=True)
    org_id = Column(String(64), nullable=False, index=True)
    vendor_id = Column(String(64), ForeignKey("vendors.id"), nullable=False, index=True)
    investigation_id = Column(String(64), ForeignKey("investigation_runs.id"), nullable=True)
    trusted_contact_name = Column(String(128), nullable=False)
    trusted_contact_phone_masked = Column(String(64), nullable=False)
    call_sid = Column(String(128), nullable=True)
    provider_mode = Column(String(32), default="SIMULATED_MODE", nullable=False)  # TWILIO_LIVE | SIMULATED_MODE
    status = Column(String(64), default="AWAITING_HUMAN_INITIATION", nullable=False)  # AWAITING_HUMAN_INITIATION | INITIATED | COMPLETED_VERIFIED | COMPLETED_DENIED | NO_ANSWER
    script_text = Column(Text, nullable=False)
    outcome_notes = Column(Text, default="", nullable=False)
    authorized_by = Column(String(128), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(String(64), primary_key=True)
    org_id = Column(String(64), nullable=False, index=True)
    entity_type = Column(String(64), nullable=False)
    entity_id = Column(String(64), nullable=False, index=True)
    action = Column(String(128), nullable=False)
    actor = Column(String(128), nullable=False)
    actor_role = Column(String(64), nullable=False)
    details_json = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class HindsightLocalMemory(Base):
    __tablename__ = "hindsight_local_memories"

    id = Column(String(64), primary_key=True)
    org_id = Column(String(64), nullable=False, index=True)
    vendor_id = Column(String(64), nullable=True, index=True)
    bank_id = Column(String(128), nullable=False, index=True)
    operation = Column(String(32), nullable=False)  # RETAIN | RECALL | REFLECT
    memory_type = Column(String(64), default="EXPERIENCE", nullable=False)
    content = Column(Text, nullable=False)
    source_invoice_id = Column(String(64), nullable=True)
    source_contract_ref = Column(String(64), nullable=True)
    verified = Column(Boolean, default=True, nullable=False)
    conflict_detected = Column(Boolean, default=False, nullable=False)
    conflict_reason = Column(Text, nullable=True)
    metadata_json = Column(JSON, default=dict, nullable=False)
    hindsight_backend = Column(String(64), default="HINDSIGHT_LOCAL_MIRROR", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
