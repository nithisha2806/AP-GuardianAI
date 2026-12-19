import datetime as dt
import re
import uuid
from decimal import Decimal
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from backend.config import settings
from backend.models import AuditEvent, EmailMessage, Vendor
from backend.services.financial_validation import check_domain_anomaly


class EmailService:
    """
    Controlled Vendor Communication (Resend & Gmail API adapters).
    Outbound emails NEVER send autonomously; an authorized reviewer must explicitly approve.
    Inbound replies are treated strictly as untrusted vendor claims requiring contract & human verification.
    """

    def approve_and_send(
        self,
        db: Session,
        email_id: str,
        approved_by: str,
        reviewer_role: str,
        edited_subject: Optional[str] = None,
        edited_body: Optional[str] = None,
    ) -> Dict[str, Any]:
        if reviewer_role not in ("AP_MANAGER", "CFO", "AP_ANALYST"):
            raise PermissionError(f"Role '{reviewer_role}' cannot authorize external vendor email.")

        msg = db.query(EmailMessage).filter_by(id=email_id).first()
        if not msg:
            raise ValueError(f"Email draft {email_id} not found")
        if msg.direction not in ("OUTBOUND_DRAFT", "OUTBOUND_SENT"):
            raise ValueError("Only outbound drafts can be approved for sending")

        if edited_subject:
            msg.subject = edited_subject
        if edited_body:
            msg.body = edited_body

        sent_via = "OUTBOX_DEMO_ADAPTER"
        external_id = f"demo-{uuid.uuid4().hex[:10]}"

        if settings.email_provider == "resend" and settings.resend_api_key:
            import resend

            resend.api_key = settings.resend_api_key
            res = resend.Emails.send({
                "from": settings.email_from,
                "to": [msg.recipient_email],
                "subject": msg.subject,
                "text": msg.body,
            })
            sent_via = "RESEND_LIVE"
            external_id = str(res.get("id") if isinstance(res, dict) else getattr(res, "id", external_id))
        elif settings.email_provider == "gmail" and settings.gmail_access_token:
            import base64
            import httpx

            raw_mime = f"To: {msg.recipient_email}\r\nSubject: {msg.subject}\r\n\r\n{msg.body}"
            b64_msg = base64.urlsafe_b64encode(raw_mime.encode("utf-8")).decode("utf-8")
            r = httpx.post(
                "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                headers={"Authorization": f"Bearer {settings.gmail_access_token}"},
                json={"raw": b64_msg},
                timeout=20.0,
            )
            r.raise_for_status()
            sent_via = "GMAIL_LIVE"
            external_id = r.json().get("id", external_id)

        msg.direction = "OUTBOUND_SENT"
        msg.approval_status = "APPROVED_AND_SENT"
        msg.approved_by = approved_by
        msg.sent_via = sent_via
        msg.external_message_id = external_id

        db.add(
            AuditEvent(
                id=f"AUD-{uuid.uuid4().hex[:10].upper()}",
                org_id=msg.org_id,
                entity_type="EMAIL",
                entity_id=msg.id,
                action="HUMAN_APPROVED_EMAIL_SENT",
                actor=approved_by,
                actor_role=reviewer_role,
                details_json={"recipient": msg.recipient_email, "sent_via": sent_via, "external_id": external_id},
            )
        )
        db.commit()
        return {
            "email_id": msg.id,
            "approval_status": msg.approval_status,
            "sent_via": sent_via,
            "external_message_id": external_id,
        }

    def ingest_inbound_reply(
        self,
        db: Session,
        vendor_id: str,
        sender_email: str,
        subject: str,
        body: str,
        invoice_id: Optional[str] = None,
        investigation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Ingest vendor email reply, check BEC domain anomalies, and extract structured settlement proposals."""
        vendor = db.query(Vendor).filter_by(id=vendor_id).first()
        if not vendor:
            raise ValueError(f"Vendor {vendor_id} not found")

        domain_check = check_domain_anomaly(vendor.approved_domain, sender_email)
        bec_flags = []
        if domain_check.get("suspicious"):
            bec_flags.append("DOMAIN_ANOMALY")
        if any(w in body.lower() for w in ["bank", "ifsc", "account number", "new account"]):
            bec_flags.append("BANK_DETAIL_MENTIONED")

        # Extract proposed unit price or credit note claim
        price_match = re.search(r"(?:INR|Rs\.?)\s*([0-9,]+(?:\.\d{1,2})?)", body, re.IGNORECASE)
        proposed_price = price_match.group(1).replace(",", "") if price_match else None
        credit_note_agreed = any(k in body.lower() for k in ["credit note", "revise", "agree", "1,000", "1000", "corrected invoice"])

        extracted = {
            "proposed_unit_price": proposed_price,
            "credit_note_agreed": credit_note_agreed,
            "requires_human_verification": True,
            "autonomous_ledger_update_blocked": True,
            "summary": (
                f"Vendor reply mentions INR {proposed_price}" if proposed_price else "Vendor reply ingested for reviewer inspection."
            ),
        }

        sender_domain = sender_email.split("@")[-1].lower() if "@" in sender_email else ""
        msg = EmailMessage(
            id=f"EML-{uuid.uuid4().hex[:8].upper()}",
            org_id=vendor.org_id,
            vendor_id=vendor.id,
            invoice_id=invoice_id,
            investigation_id=investigation_id,
            direction="INBOUND_SUSPICIOUS" if domain_check.get("suspicious") else "INBOUND_REPLY",
            sender_email=sender_email,
            sender_domain=sender_domain,
            recipient_email=settings.email_from,
            subject=subject,
            body=body,
            extracted_reply_json=extracted,
            bec_flags_json=bec_flags,
            approval_status="INGESTED",
        )
        db.add(msg)
        db.add(
            AuditEvent(
                id=f"AUD-{uuid.uuid4().hex[:10].upper()}",
                org_id=vendor.org_id,
                entity_type="EMAIL",
                entity_id=msg.id,
                action="INBOUND_VENDOR_REPLY_INGESTED",
                actor="EMAIL_WEBHOOK",
                actor_role="SYSTEM",
                details_json={"sender_email": sender_email, "bec_flags": bec_flags, "extracted": extracted},
            )
        )
        db.commit()
        return {
            "email_id": msg.id,
            "direction": msg.direction,
            "domain_check": domain_check,
            "extracted": extracted,
        }


email_service = EmailService()
