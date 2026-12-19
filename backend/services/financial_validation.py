import datetime as dt
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional
from rapidfuzz import fuzz

from backend.models import (
    ApprovalPolicy,
    Contract,
    GoodsReceipt,
    Invoice,
    PurchaseOrder,
    Vendor,
    VendorChangeHistory,
)


def _d(val: Any) -> Decimal:
    if isinstance(val, Decimal):
        return val
    if val is None:
        return Decimal("0.00")
    return Decimal(str(val))


def _q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def check_domain_anomaly(approved_domain: str, incoming_email: Optional[str]) -> Dict[str, Any]:
    """Detect lookalike domains / Business Email Compromise indicators."""
    if not incoming_email or "@" not in incoming_email:
        return {"suspicious": False, "approved_domain": approved_domain, "incoming_domain": None, "similarity": 100.0, "reason": "No incoming email domain"}
    incoming_domain = incoming_email.split("@", 1)[1].strip().lower()
    app_dom = (approved_domain or "").strip().lower()
    if incoming_domain == app_dom:
        return {"suspicious": False, "approved_domain": app_dom, "incoming_domain": incoming_domain, "similarity": 100.0, "reason": "Exact match with approved vendor domain"}

    similarity = float(fuzz.ratio(app_dom, incoming_domain))
    is_lookalike = similarity >= 75.0 or app_dom.split(".")[0] in incoming_domain
    return {
        "suspicious": True,
        "severity": "CRITICAL" if is_lookalike else "HIGH",
        "approved_domain": app_dom,
        "incoming_domain": incoming_domain,
        "similarity": round(similarity, 1),
        "is_lookalike": is_lookalike,
        "reason": (
            f"Potential Business Email Compromise: incoming domain '{incoming_domain}' closely mimics "
            f"approved vendor domain '{app_dom}' ({round(similarity, 1)}% string similarity)."
            if is_lookalike
            else f"Unrecognized sender domain '{incoming_domain}' differs from approved domain '{app_dom}'."
        ),
    }


def validate_three_way_match(
    invoice: Invoice,
    po: Optional[PurchaseOrder],
    grn: Optional[GoodsReceipt],
    contract: Optional[Contract],
    policy: Optional[ApprovalPolicy],
) -> Dict[str, Any]:
    """Deterministic Decimal 3-way match (Invoice vs PO vs GRN) and Contract pricing validation."""
    findings: List[Dict[str, Any]] = []
    contradictions: List[Dict[str, Any]] = []
    disputed_total = Decimal("0.00")
    accepted_payable_total = Decimal("0.00")

    po_items_by_sku = {item.sku: item for item in (po.items if po else [])}
    grn_items_by_sku = {item.sku: item for item in (grn.items if grn else [])}
    clauses_by_sku = {c.get("sku"): c for c in (contract.pricing_clauses_json if contract else [])}

    tol_pct = _d(policy.price_variance_tolerance_pct if policy else "0.50")

    for line in invoice.items:
        inv_qty = _d(line.quantity)
        inv_price = _d(line.unit_price)
        inv_line_total = _q2(inv_qty * inv_price)

        po_item = po_items_by_sku.get(line.sku)
        grn_item = grn_items_by_sku.get(line.sku)
        clause = clauses_by_sku.get(line.sku)

        # 1. Contract pricing check
        expected_price = inv_price
        if clause and clause.get("unit_price") is not None:
            expected_price = _d(clause["unit_price"])
        elif po_item:
            expected_price = _d(po_item.unit_price)

        if inv_price != expected_price and expected_price > Decimal("0.00"):
            price_diff = inv_price - expected_price
            variance_pct = _q2((abs(price_diff) / expected_price) * Decimal("100.00"))
            overcharge = _q2(price_diff * inv_qty)
            if variance_pct > tol_pct or overcharge > Decimal("0.00"):
                disputed_total += abs(overcharge)
                findings.append({
                    "category": "CONTRACT_PRICE_MISMATCH",
                    "severity": "HIGH" if abs(overcharge) >= Decimal("25000.00") else "MEDIUM",
                    "sku": line.sku,
                    "title": f"Contract Unit Price Discrepancy on {line.sku}",
                    "expected_value": f"INR {expected_price:,.2f}",
                    "actual_value": f"INR {inv_price:,.2f}",
                    "disputed_amount": str(abs(overcharge)),
                    "variance_pct": str(variance_pct),
                    "clause_ref": clause.get("clause") if clause else "PO",
                    "detail": (
                        f"Invoice billed {inv_qty} x INR {inv_price:,.2f} vs contracted rate INR {expected_price:,.2f} "
                        f"(Clause {clause.get('clause', 'N/A') if clause else 'PO'}). Overcharge = INR {abs(overcharge):,.2f}."
                    ),
                })
                contradictions.append({
                    "source_a": f"Invoice {invoice.invoice_number}",
                    "claim_a": f"Unit price INR {inv_price:,.2f}",
                    "source_b": f"Contract {contract.contract_number if contract else 'PO'} Clause {clause.get('clause', '-') if clause else '-'}",
                    "claim_b": f"Firm contracted unit price INR {expected_price:,.2f}",
                    "financial_impact": str(abs(overcharge)),
                })

        # 2. GRN Quantity & Damaged Goods check
        if grn_item:
            acc_qty = _d(grn_item.accepted_qty)
            dmg_qty = _d(grn_item.damaged_qty)
            rej_qty = _d(grn_item.rejected_qty)
            if inv_qty > acc_qty:
                short_or_dmg_qty = inv_qty - acc_qty
                disputed_qty_val = _q2(short_or_dmg_qty * expected_price)
                accepted_val = _q2(acc_qty * expected_price)
                disputed_total += disputed_qty_val
                accepted_payable_total += accepted_val
                findings.append({
                    "category": "DAMAGED_GOODS" if dmg_qty > 0 else "QUANTITY_MISMATCH",
                    "severity": "HIGH" if disputed_qty_val >= Decimal("50000.00") else "MEDIUM",
                    "sku": line.sku,
                    "title": f"GRN Quantity Discrepancy ({int(dmg_qty)} damaged, {int(acc_qty)} accepted vs {int(inv_qty)} invoiced)",
                    "expected_value": f"{int(acc_qty)} accepted units (INR {accepted_val:,.2f})",
                    "actual_value": f"{int(inv_qty)} invoiced units (INR {inv_line_total:,.2f})",
                    "disputed_amount": str(disputed_qty_val),
                    "invoice_qty": str(inv_qty),
                    "accepted_qty": str(acc_qty),
                    "damaged_qty": str(dmg_qty),
                    "rejected_qty": str(rej_qty),
                    "detail": (
                        f"GRN {grn.grn_number if grn else ''} remarks: '{grn.receiver_remarks if grn else ''}'. "
                        f"Disputed value for {int(short_or_dmg_qty)} units = INR {disputed_qty_val:,.2f}. "
                        f"Recommended partial payment for {int(acc_qty)} accepted units = INR {accepted_val:,.2f}."
                    ),
                })
                contradictions.append({
                    "source_a": f"Invoice {invoice.invoice_number}",
                    "claim_a": f"Billed {int(inv_qty)} units of {line.sku} (INR {inv_line_total:,.2f})",
                    "source_b": f"Scanned GRN {grn.grn_number if grn else ''}",
                    "claim_b": f"Handwritten remark: {int(dmg_qty)} damaged, {int(acc_qty)} accepted",
                    "financial_impact": str(disputed_qty_val),
                })
            else:
                accepted_payable_total += _q2(inv_qty * expected_price)
        else:
            accepted_payable_total += _q2(inv_qty * expected_price)

    # 3. Contract expiry check
    if contract and (invoice.invoice_date < contract.effective_date or invoice.invoice_date > contract.expiry_date):
        findings.append({
            "category": "CONTRACT_EXPIRED",
            "severity": "HIGH",
            "title": "Invoice Date Outside Contract Validity Window",
            "expected_value": f"{contract.effective_date} to {contract.expiry_date}",
            "actual_value": str(invoice.invoice_date),
            "disputed_amount": str(invoice.total_amount),
            "detail": f"Invoice dated {invoice.invoice_date} falls outside contract {contract.contract_number}.",
        })

    # 4. Early payment discount opportunity
    early_discount = None
    if contract and _d(contract.early_payment_discount_pct) > Decimal("0.00") and disputed_total == Decimal("0.00"):
        disc_pct = _d(contract.early_payment_discount_pct)
        savings = _q2(_d(invoice.total_amount) * (disc_pct / Decimal("100.00")))
        early_discount = {
            "eligible": True,
            "discount_pct": str(disc_pct),
            "window_days": contract.early_payment_days,
            "potential_savings": str(savings),
            "note": f"Pay within {contract.early_payment_days} days to capture {disc_pct}% discount (save INR {savings:,.2f}). Requires human approval.",
        }

    return {
        "findings": findings,
        "contradictions": contradictions,
        "disputed_amount": str(_q2(disputed_total)),
        "recommended_payable_amount": str(_q2(accepted_payable_total)),
        "early_payment_opportunity": early_discount,
        "three_way_match_passed": len(findings) == 0,
    }


def detect_invoice_splitting(invoice: Invoice, peer_invoices: List[Invoice], policy: Optional[ApprovalPolicy]) -> Optional[Dict[str, Any]]:
    """Detect fragmented invoices submitted around the same PO/vendor just under approval thresholds."""
    threshold = _d(policy.auto_approve_limit if policy else "100000.00")
    window_peers = [
        inv for inv in peer_invoices
        if inv.vendor_id == invoice.vendor_id
        and inv.po_id == invoice.po_id
        and abs((inv.invoice_date - invoice.invoice_date).days) <= 3
        and _d(inv.total_amount) < threshold
    ]
    if len(window_peers) >= 2 and _d(invoice.total_amount) < threshold:
        combined = _q2(sum(_d(i.total_amount) for i in window_peers))
        if combined >= threshold:
            return {
                "category": "INVOICE_SPLITTING",
                "severity": "HIGH",
                "title": f"Potential Invoice Splitting Detected ({len(window_peers)} invoices totaling INR {combined:,.2f})",
                "expected_value": f"Consolidated invoice or manager approval (>= INR {threshold:,.2f})",
                "actual_value": f"{len(window_peers)} split invoices each < INR {threshold:,.2f}",
                "disputed_amount": str(combined),
                "invoice_numbers": [i.invoice_number for i in window_peers],
                "detail": (
                    f"Invoices {', '.join(i.invoice_number for i in window_peers)} from vendor {invoice.vendor_id} "
                    f"on PO {invoice.po_id} within 3 days are individually below INR {threshold:,.2f} "
                    f"but aggregate to INR {combined:,.2f}."
                ),
            }
    return None


def detect_duplicate_invoices(invoice: Invoice, peer_invoices: List[Invoice]) -> Optional[Dict[str, Any]]:
    for other in peer_invoices:
        if other.id == invoice.id:
            continue
        if (
            other.vendor_id == invoice.vendor_id
            and _d(other.total_amount) == _d(invoice.total_amount)
            and other.po_id == invoice.po_id
            and abs((other.invoice_date - invoice.invoice_date).days) <= 7
            and other.scenario_tag != "SPLIT_INVOICE"
        ):
            return {
                "category": "DUPLICATE_INVOICE",
                "severity": "CRITICAL",
                "title": f"Potential Duplicate Invoice of {other.invoice_number}",
                "expected_value": "Unique billing per PO/receipt",
                "actual_value": f"Duplicate INR {_d(invoice.total_amount):,.2f} matching {other.invoice_number}",
                "disputed_amount": str(_d(invoice.total_amount)),
                "detail": f"Matches {other.invoice_number} for identical vendor, PO, and amount within 7 days.",
            }
    return None


def compute_priority_and_risk(
    invoice: Invoice,
    findings: List[Dict[str, Any]],
    bec_check: Dict[str, Any],
    bank_changed: bool,
    vendor: Optional[Vendor],
    graph_findings: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Explainable deterministic priority & risk scoring (0-100)."""
    risk = 10
    reasons: List[str] = []

    if bec_check.get("suspicious"):
        risk += 45
        reasons.append("+45 BEC/lookalike domain indicator")
    if bank_changed:
        risk += 30
        reasons.append("+30 unverified vendor bank account change")
    disputed = sum(_d(f.get("disputed_amount")) for f in findings)
    if disputed >= Decimal("500000.00"):
        risk += 30
        reasons.append("+30 high financial exposure (>= INR 5,00,000)")
    elif disputed >= Decimal("50000.00"):
        risk += 22
        reasons.append("+22 material discrepancy (>= INR 50,000)")
    elif disputed > Decimal("0.00"):
        risk += 12
        reasons.append("+12 financial variance detected")

    if vendor and vendor.recurring_exception_count > 0:
        add_r = min(15, vendor.recurring_exception_count * 5)
        risk += add_r
        reasons.append(f"+{add_r} recurring vendor discrepancy history ({vendor.recurring_exception_count})")

    if graph_findings:
        risk += 15
        reasons.append(f"+15 knowledge graph anomaly ({len(graph_findings)} finding(s))")

    days_to_due = (invoice.due_date - dt.date.today()).days
    urgency_pts = 15 if days_to_due <= 7 else (10 if days_to_due <= 15 else 5)
    priority = min(100, risk + urgency_pts)
    risk = min(100, risk)
    reasons.append(f"+{urgency_pts} due-date urgency ({days_to_due}d remaining)")

    return {
        "risk_score": risk,
        "priority_score": priority,
        "priority_explanation": "; ".join(reasons),
    }
