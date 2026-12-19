from decimal import Decimal
from typing import Any, Dict, List
from sqlalchemy.orm import Session

from backend.models import (
    DocumentRecord,
    ExceptionCase,
    ExtractedField,
    FieldCorrection,
    HindsightLocalMemory,
    HumanApprovalRequest,
    InvestigationRun,
    Invoice,
)


def compute_evaluation_metrics(db: Session, org_id: str) -> Dict[str, Any]:
    """Compute real measured evaluation metrics from stored synthetic test records & human feedback."""
    fields = (
        db.query(ExtractedField)
        .join(DocumentRecord, DocumentRecord.id == ExtractedField.document_id)
        .filter(DocumentRecord.org_id == org_id)
        .all()
    )
    corrections = db.query(FieldCorrection).all()
    exceptions = db.query(ExceptionCase).filter_by(org_id=org_id).all()
    runs = db.query(InvestigationRun).filter_by(org_id=org_id).all()
    approvals = db.query(HumanApprovalRequest).filter_by(org_id=org_id).all()
    invoices = db.query(Invoice).filter_by(org_id=org_id).all()

    total_fields = len(fields)
    avg_conf = round(sum(f.confidence for f in fields) / total_fields, 3) if total_fields else 0.0
    corrected_count = len(corrections)
    extraction_accuracy = round(max(0.0, (total_fields - corrected_count) / total_fields) * 100, 1) if total_fields else None

    # Labeled ground-truth scenario expectations on seeded synthetic invoices
    expected_anomaly_tags = {"SCENARIO_A", "SCENARIO_B", "SCENARIO_C", "SPLIT_INVOICE"}
    flagged_invoice_ids = {e.invoice_id for e in exceptions if e.status != "FALSE_POSITIVE"}
    fp_count = sum(1 for e in exceptions if e.status == "FALSE_POSITIVE")

    tp = sum(1 for inv in invoices if inv.scenario_tag in expected_anomaly_tags and inv.id in flagged_invoice_ids)
    fn = sum(1 for inv in invoices if inv.scenario_tag in expected_anomaly_tags and inv.id not in flagged_invoice_ids and any(r.invoice_id == inv.id for r in runs))
    evaluated_clean = sum(1 for inv in invoices if inv.scenario_tag == "CLEAN_EARLY_DISCOUNT" and any(r.invoice_id == inv.id for r in runs))
    clean_fp = sum(1 for inv in invoices if inv.scenario_tag == "CLEAN_EARLY_DISCOUNT" and inv.id in flagged_invoice_ids)

    precision = round((tp / (tp + clean_fp)) * 100, 1) if (tp + clean_fp) > 0 else None
    recall = round((tp / (tp + fn)) * 100, 1) if (tp + fn) > 0 else None
    false_positive_rate = round((fp_count / max(1, len(exceptions))) * 100, 1) if exceptions else 0.0

    mem_runs = [r for r in runs if r.memory_assisted]
    decided = [a for a in approvals if a.status != "PENDING"]
    overrides = [a for a in decided if a.status in ("REJECTED", "FALSE_POSITIVE")]
    human_override_rate = round((len(overrides) / len(decided)) * 100, 1) if decided else 0.0
    avg_duration_ms = int(sum(r.duration_ms for r in runs) / len(runs)) if runs else 0

    return {
        "measured_from_records": True,
        "sample_counts": {
            "documents_parsed": db.query(DocumentRecord).filter_by(org_id=org_id).count(),
            "extracted_fields": total_fields,
            "investigations_run": len(runs),
            "exceptions_detected": len(exceptions),
            "human_decisions": len(decided),
        },
        "extraction_accuracy_pct": extraction_accuracy,
        "avg_field_confidence": avg_conf,
        "exception_precision_pct": precision,
        "exception_recall_pct": recall,
        "false_positive_rate_pct": false_positive_rate,
        "memory_assisted_investigations": len(mem_runs),
        "memory_bank_entries": db.query(HindsightLocalMemory).filter_by(org_id=org_id).count(),
        "human_override_rate_pct": human_override_rate,
        "avg_investigation_duration_ms": avg_duration_ms,
        "note": "Metrics are computed strictly from actual DB investigations, corrections, and synthetic ground-truth labels; null means not yet run.",
    }
