from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class BoundingBoxOut(BaseModel):
    x: Optional[float] = None
    y: Optional[float] = None
    w: Optional[float] = None
    h: Optional[float] = None
    page_number: int = 1
    location_status: str = "VERIFIED_COORDINATES"


class ExtractedFieldOut(BaseModel):
    id: str
    document_id: str
    field_name: str
    field_value: str
    page_number: int
    bbox_x: Optional[float] = None
    bbox_y: Optional[float] = None
    bbox_w: Optional[float] = None
    bbox_h: Optional[float] = None
    location_status: str
    confidence: float
    extraction_method: str
    verified_by_human: bool

    model_config = ConfigDict(from_attributes=True)


class FieldCorrectionCreate(BaseModel):
    new_value: str = Field(..., min_length=1)
    corrected_by: str = Field(default="AP Manager")
    reason: str = Field(..., min_length=3)


class InvestigateRequest(BaseModel):
    mode: str = Field(default="STANDARD", pattern="^(STANDARD|FORENSICS|NO_MEMORY)$")
    actor: str = Field(default="AP Analyst")
    actor_role: str = Field(default="AP_ANALYST")


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(APPROVED|REJECTED|MORE_EVIDENCE|ESCALATED|FALSE_POSITIVE)$")
    reviewer: str = Field(default="Priya Sharma")
    reviewer_role: str = Field(default="AP_MANAGER")
    comment: str = Field(default="")


class EmailSendApprovalRequest(BaseModel):
    approved_by: str = Field(default="Priya Sharma")
    reviewer_role: str = Field(default="AP_MANAGER")
    edited_subject: Optional[str] = None
    edited_body: Optional[str] = None


class InboundEmailWebhook(BaseModel):
    vendor_id: str
    invoice_id: Optional[str] = None
    investigation_id: Optional[str] = None
    sender_email: str
    subject: str
    body: str


class VoiceCallInitiateRequest(BaseModel):
    vendor_id: str
    investigation_id: Optional[str] = None
    authorized_by: str = Field(default="Vikram Mehta")
    reviewer_role: str = Field(default="CFO")
    use_registered_trusted_contact: bool = True


class VoiceCallOutcomeRequest(BaseModel):
    outcome: str = Field(..., pattern="^(COMPLETED_VERIFIED|COMPLETED_DENIED|NO_ANSWER)$")
    notes: str = Field(default="")
    recorded_by: str = Field(default="Vikram Mehta")


class PolicyCreateRequest(BaseModel):
    name: str
    auto_approve_limit: Decimal
    manager_approval_limit: Decimal
    cfo_approval_limit: Decimal
    discrepancy_escalation_threshold: Decimal
    price_variance_tolerance_pct: Decimal
    qty_variance_tolerance_pct: Decimal
    require_voice_for_bank_change: bool = True
    notes: str = ""
    updated_by: str = "CFO"


class HindsightQueryRequest(BaseModel):
    org_id: str = "org-acme-001"
    vendor_id: Optional[str] = None
    query: str
    mode: str = Field(default="recall", pattern="^(recall|reflect)$")


class GraphQueryRequest(BaseModel):
    question: str
    vendor_id: Optional[str] = None
