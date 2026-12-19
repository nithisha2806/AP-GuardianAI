import uuid
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from backend.config import settings
from backend.models import AuditEvent, Vendor, VoiceVerificationCall


class VoiceVerificationService:
    """
    Twilio Programmable Voice Verification Service.
    Mandatory safety rules:
    1. Only an authorized employee (AP_MANAGER / CFO) may initiate a call.
    2. Calls ONLY go to the vendor's previously registered trusted contact phone—never a number from a suspicious email.
    3. Controlled voice script never discloses existing confidential bank account numbers.
    4. Initiating a call NEVER marks verification as succeeded; explicit outcome recording + human approval is required.
    """

    @staticmethod
    def _mask_phone(phone: str) -> str:
        digits = "".join(ch for ch in phone if ch.isdigit())
        if len(digits) < 4:
            return "****"
        return f"******{digits[-4:]}"

    def initiate_trusted_call(
        self,
        db: Session,
        vendor_id: str,
        authorized_by: str,
        reviewer_role: str,
        investigation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if reviewer_role not in ("AP_MANAGER", "CFO"):
            raise PermissionError(f"Role '{reviewer_role}' is not authorized to initiate voice bank-change verification.")

        vendor = db.query(Vendor).filter_by(id=vendor_id).first()
        if not vendor:
            raise ValueError(f"Vendor {vendor_id} not found")

        script_text = (
            f"Hello {vendor.trusted_contact_name}, this is an automated security verification call from Acme Enterprise "
            f"Accounts Payable regarding a remittance bank update request received for {vendor.name}. "
            "For security, we do not disclose existing account details. Please confirm whether your finance team "
            "formally authorized a change to your settlement bank account this week."
        )

        provider_mode = "SIMULATED_MODE"
        call_sid = f"SIM-CALL-{uuid.uuid4().hex[:10].upper()}"
        status = "INITIATED"

        if settings.twilio_account_sid and settings.twilio_auth_token and settings.twilio_from_number:
            from twilio.rest import Client

            tw = Client(settings.twilio_account_sid, settings.twilio_auth_token)
            twiml = f"<Response><Say voice='Polly.Aditi'>{script_text}</Say></Response>"
            call = tw.calls.create(
                to=vendor.trusted_contact_phone,
                from_=settings.twilio_from_number,
                twiml=twiml,
                status_callback=settings.twilio_status_callback_url or None,
            )
            call_sid = call.sid
            provider_mode = "TWILIO_LIVE"

        rec = VoiceVerificationCall(
            id=f"VVC-{uuid.uuid4().hex[:8].upper()}",
            org_id=vendor.org_id,
            vendor_id=vendor.id,
            investigation_id=investigation_id,
            trusted_contact_name=vendor.trusted_contact_name,
            trusted_contact_phone_masked=self._mask_phone(vendor.trusted_contact_phone),
            call_sid=call_sid,
            provider_mode=provider_mode,
            status=status,
            script_text=script_text,
            outcome_notes="Call initiated to pre-registered trusted contact; awaiting verification outcome.",
            authorized_by=authorized_by,
        )
        db.add(rec)
        db.add(
            AuditEvent(
                id=f"AUD-{uuid.uuid4().hex[:10].upper()}",
                org_id=vendor.org_id,
                entity_type="VOICE_VERIFICATION",
                entity_id=rec.id,
                action="TRUSTED_CONTACT_CALL_INITIATED",
                actor=authorized_by,
                actor_role=reviewer_role,
                details_json={
                    "vendor_id": vendor.id,
                    "trusted_contact": vendor.trusted_contact_name,
                    "phone_masked": rec.trusted_contact_phone_masked,
                    "provider_mode": provider_mode,
                    "call_sid": call_sid,
                    "verification_succeeded": False,
                },
            )
        )
        db.commit()
        return {
            "call_id": rec.id,
            "call_sid": call_sid,
            "provider_mode": provider_mode,
            "status": status,
            "trusted_contact_name": rec.trusted_contact_name,
            "trusted_contact_phone_masked": rec.trusted_contact_phone_masked,
            "script_text": script_text,
            "verification_completed": False,
        }

    def record_outcome(
        self,
        db: Session,
        call_id: str,
        outcome: str,
        notes: str,
        recorded_by: str,
    ) -> Dict[str, Any]:
        rec = db.query(VoiceVerificationCall).filter_by(id=call_id).first()
        if not rec:
            raise ValueError(f"VoiceVerificationCall {call_id} not found")
        rec.status = outcome
        rec.outcome_notes = notes
        db.add(
            AuditEvent(
                id=f"AUD-{uuid.uuid4().hex[:10].upper()}",
                org_id=rec.org_id,
                entity_type="VOICE_VERIFICATION",
                entity_id=rec.id,
                action="VOICE_VERIFICATION_OUTCOME_RECORDED",
                actor=recorded_by,
                actor_role="AP_MANAGER",
                details_json={"outcome": outcome, "notes": notes},
            )
        )
        db.commit()
        return {"call_id": rec.id, "status": rec.status, "outcome_notes": rec.outcome_notes}


voice_service = VoiceVerificationService()
