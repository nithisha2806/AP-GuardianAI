import asyncio
import datetime as dt
import json
import sqlite3
import time
import uuid
from decimal import Decimal
from typing import Any, Dict, List, Optional

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from sqlalchemy.orm import Session

from backend.agents.state import InvestigationState
from backend.config import DATA_DIR, settings
from backend.database import db_session
from backend.mcp_server.client import ERPMSPClient
from backend.models import (
    ApprovalPolicy,
    AuditEvent,
    Contract,
    DocumentRecord,
    ExceptionCase,
    GoodsReceipt,
    HumanApprovalRequest,
    InvestigationRun,
    Invoice,
    PurchaseOrder,
    Vendor,
    VoiceVerificationCall,
)
from backend.services.document_intelligence import document_intelligence_service
from backend.services.financial_validation import (
    check_domain_anomaly,
    compute_priority_and_risk,
    detect_duplicate_invoices,
    detect_invoice_splitting,
    validate_three_way_match,
)
from backend.services.graph_service import graph_service
from backend.services.hindsight_service import hindsight_service


def _run_coro(coro):
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop and loop.is_running():
        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()
    return asyncio.run(coro)


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def _timeline_entry(agent: str, step: str, title: str, detail: str, evidence: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "timestamp": _now_iso(),
        "agent": agent,
        "step": step,
        "title": title,
        "detail": detail,
        "evidence": evidence or {},
    }


def _persist_run_snapshot(state: InvestigationState, status: str) -> None:
    with db_session() as db:
        run = db.query(InvestigationRun).filter_by(id=state["investigation_id"]).first()
        if not run:
            return
        run.status = status
        run.risk_score = state.get("risk_score", 0)
        run.priority_score = state.get("priority_score", 0)
        run.priority_explanation = state.get("priority_explanation", "")
        run.memory_assisted = state.get("memory_assisted", False)
        run.memory_conflict_detected = state.get("memory_conflict_detected", False)
        run.summary = state.get("summary", "")
        run.contradictions_json = state.get("contradictions", [])
        run.validation_result_json = state.get("validation_result", {})
        run.resolution_proposal_json = state.get("resolution_proposal", {})
        run.timeline_json = state.get("timeline", [])
        run.mcp_trace_json = state.get("mcp_trace", [])
        run.hindsight_events_json = state.get("hindsight_events", [])
        run.graph_findings_json = state.get("graph_findings", [])
        run.forensic_chain_json = state.get("forensic_chain", [])
        elapsed = int(time.time() * 1000) - state.get("started_at_ms", int(time.time() * 1000))
        run.duration_ms = max(1, elapsed)


# ---------------------------------------------------------------------------
# LangGraph Specialized Agent Nodes
# ---------------------------------------------------------------------------

def document_intelligence_node(state: InvestigationState) -> Dict[str, Any]:
    timeline = list(state.get("timeline") or [])
    results: List[Dict[str, Any]] = []
    with db_session() as db:
        inv = db.query(Invoice).filter_by(id=state["invoice_id"]).first()
        doc_ids = []
        if inv:
            if inv.document_id:
                doc_ids.append(inv.document_id)
            if inv.grn_id:
                grn = db.query(GoodsReceipt).filter_by(id=inv.grn_id).first()
                if grn and grn.document_id:
                    doc_ids.append(grn.document_id)
            if inv.po_id:
                po = db.query(PurchaseOrder).filter_by(id=inv.po_id).first()
                if po and po.document_id:
                    doc_ids.append(po.document_id)
            if inv.contract_id:
                cnt = db.query(Contract).filter_by(id=inv.contract_id).first()
                if cnt and cnt.document_id:
                    doc_ids.append(cnt.document_id)
            # Also any correspondence docs for same vendor
            corr_docs = db.query(DocumentRecord).filter_by(vendor_id=inv.vendor_id, doc_type="CORRESPONDENCE").all()
            for cd in corr_docs:
                doc_ids.append(cd.id)

        for did in dict.fromkeys(doc_ids):
            doc = db.query(DocumentRecord).filter_by(id=did).first()
            if doc:
                out = document_intelligence_service.process_document(db, doc)
                results.append(out)

    total_fields = sum(len(r.get("fields", [])) for r in results)
    verified_bbox = sum(1 for r in results for f in r.get("fields", []) if f.get("location_status") == "VERIFIED_COORDINATES")
    timeline.append(
        _timeline_entry(
            "Document Intelligence Agent",
            "document_extraction",
            f"Parsed {len(results)} linked financial document(s)",
            f"Extracted {total_fields} field(s) with {verified_bbox} coordinate-grounded bounding box(es) via Docling/PyMuPDF/RapidOCR + VLM adapter.",
            {"documents_processed": len(results), "total_fields": total_fields, "verified_bboxes": verified_bbox},
        )
    )
    return {"doc_extraction_results": results, "timeline": timeline}


def mcp_retrieval_node(state: InvestigationState) -> Dict[str, Any]:
    timeline = list(state.get("timeline") or [])
    client = ERPMSPClient()
    org_id = state["org_id"]
    inv_id = state["invoice_id"]
    vendor_id = state["vendor_id"]

    with db_session() as db:
        inv = db.query(Invoice).filter_by(id=inv_id).first()
        po_id = inv.po_id if inv else None
        grn_id = inv.grn_id if inv else None
        total_amt = str(inv.total_amount) if inv else "0.00"

    async def _fetch_all():
        v_data = await client.call_tool("get_vendor_details", {"vendor_id": vendor_id, "org_id": org_id})
        v_hist = await client.call_tool("get_vendor_history", {"vendor_id": vendor_id, "org_id": org_id})
        po_data = await client.call_tool("get_purchase_order", {"po_id": po_id, "org_id": org_id}) if po_id else {}
        po_items = await client.call_tool("get_purchase_order_items", {"po_id": po_id, "org_id": org_id}) if po_id else {"items": []}
        grn_data = await client.call_tool("get_goods_receipt", {"grn_or_po_id": grn_id or po_id, "org_id": org_id}) if (grn_id or po_id) else {}
        cnt_data = await client.call_tool("get_contract_terms", {"vendor_id": vendor_id, "org_id": org_id})
        inv_hist = await client.call_tool("get_invoice_history", {"vendor_id": vendor_id, "org_id": org_id})
        pol_data = await client.call_tool("get_approval_policy", {"org_id": org_id})
        chg_data = await client.call_tool("get_vendor_change_history", {"vendor_id": vendor_id, "org_id": org_id})
        sim_data = await client.call_tool("search_similar_transactions", {"vendor_id": vendor_id, "amount": total_amt, "org_id": org_id})
        return v_data, v_hist, po_data, po_items, grn_data, cnt_data, inv_hist, pol_data, chg_data, sim_data

    v_data, v_hist, po_data, po_items, grn_data, cnt_data, inv_hist, pol_data, chg_data, sim_data = _run_coro(_fetch_all())
    mcp_trace = list(state.get("mcp_trace") or []) + client.trace

    timeline.append(
        _timeline_entry(
            "ERP MCP Tool Agent",
            "mcp_retrieval",
            f"Executed {len(client.trace)} read-only MCP ERP calls",
            "Retrieved vendor master, PO line items, GRN receipts, contracts, active policy, change history, and similar transactions via FastMCP.",
            {"tools_called": [t["tool"] for t in client.trace]},
        )
    )
    return {
        "mcp_trace": mcp_trace,
        "vendor_data": {**v_data, "history": v_hist, "similar_transactions": sim_data.get("matches", [])},
        "po_data": po_data,
        "po_items": po_items.get("items", []),
        "grn_data": grn_data,
        "contracts_data": cnt_data.get("contracts", []),
        "invoice_history": inv_hist.get("invoices", []),
        "active_policy": pol_data,
        "vendor_changes": chg_data.get("changes", []),
        "timeline": timeline,
    }


def financial_validation_node(state: InvestigationState) -> Dict[str, Any]:
    timeline = list(state.get("timeline") or [])
    findings: List[Dict[str, Any]] = list(state.get("findings") or [])
    contradictions: List[Dict[str, Any]] = list(state.get("contradictions") or [])

    with db_session() as db:
        inv = db.query(Invoice).filter_by(id=state["invoice_id"]).first()
        po = db.query(PurchaseOrder).filter_by(id=inv.po_id).first() if inv and inv.po_id else None
        grn = db.query(GoodsReceipt).filter_by(id=inv.grn_id).first() if inv and inv.grn_id else None
        cnt = db.query(Contract).filter_by(id=inv.contract_id).first() if inv and inv.contract_id else None
        pol = db.query(ApprovalPolicy).filter_by(org_id=state["org_id"], active=True).order_by(ApprovalPolicy.version.desc()).first()
        peers = db.query(Invoice).filter_by(org_id=state["org_id"]).all()

        val_res = validate_three_way_match(inv, po, grn, cnt, pol)
        split_finding = detect_invoice_splitting(inv, peers, pol)
        dup_finding = detect_duplicate_invoices(inv, peers)

    findings.extend(val_res["findings"])
    contradictions.extend(val_res["contradictions"])
    if split_finding:
        findings.append(split_finding)
    if dup_finding:
        findings.append(dup_finding)

    timeline.append(
        _timeline_entry(
            "Financial Validation & Contract Agent",
            "financial_validation",
            "Completed deterministic Decimal 3-way match & contract check" if val_res["three_way_match_passed"] else f"Detected {len(findings)} financial discrepancy/pattern(s)",
            f"Disputed amount: INR {Decimal(val_res['disputed_amount']):,.2f} | Recommended payable: INR {Decimal(val_res['recommended_payable_amount']):,.2f}.",
            {"disputed_amount": val_res["disputed_amount"], "recommended_payable_amount": val_res["recommended_payable_amount"], "early_discount": val_res.get("early_payment_opportunity")},
        )
    )
    return {
        "validation_result": val_res,
        "splitting_finding": split_finding,
        "duplicate_finding": dup_finding,
        "findings": findings,
        "contradictions": contradictions,
        "timeline": timeline,
    }


def vendor_intelligence_node(state: InvestigationState) -> Dict[str, Any]:
    timeline = list(state.get("timeline") or [])
    findings = list(state.get("findings") or [])
    contradictions = list(state.get("contradictions") or [])

    with db_session() as db:
        inv = db.query(Invoice).filter_by(id=state["invoice_id"]).first()
        vendor = db.query(Vendor).filter_by(id=state["vendor_id"]).first()
        bec_check = check_domain_anomaly(vendor.approved_domain if vendor else "", inv.submitted_sender_email if inv else None)
        bank_changed = bool(
            inv
            and vendor
            and inv.submitted_bank_account_masked
            and inv.submitted_bank_account_masked != vendor.bank_account_masked
        )
        v_domain = vendor.approved_domain if vendor else ""
        v_bank_name = vendor.bank_name if vendor else ""
        v_bank_masked = vendor.bank_account_masked if vendor else ""
        v_ifsc = vendor.ifsc_code if vendor else ""
        inv_total = str(inv.total_amount if inv else "0.00")
        inv_sender = inv.submitted_sender_email if inv else ""
        inv_bank = inv.submitted_bank_account_masked if inv else ""
        inv_ifsc = inv.submitted_ifsc if inv else ""

    if bec_check.get("suspicious"):
        findings.append({
            "category": "BEC_IMPERSONATION",
            "severity": "CRITICAL",
            "title": f"Business Email Compromise Warning: {bec_check['incoming_domain']} vs {bec_check['approved_domain']}",
            "expected_value": v_domain,
            "actual_value": bec_check["incoming_domain"],
            "disputed_amount": inv_total,
            "detail": bec_check["reason"],
        })
        contradictions.append({
            "source_a": f"Incoming Email ({inv_sender})",
            "claim_a": f"Requests urgent remittance to {inv_bank} ({inv_ifsc})",
            "source_b": f"Approved Vendor Master ({v_domain})",
            "claim_b": f"Registered bank is {v_bank_name} {v_bank_masked} ({v_ifsc})",
            "financial_impact": inv_total,
        })

    if bank_changed:
        findings.append({
            "category": "BANK_CHANGE",
            "severity": "CRITICAL",
            "title": "Unverified Vendor Bank Account & IFSC Change",
            "expected_value": f"{v_bank_masked} ({v_ifsc})",
            "actual_value": f"{inv_bank} ({inv_ifsc})",
            "disputed_amount": inv_total,
            "detail": "Submitted bank account differs from approved master record. Out-of-band verification with registered trusted contact mandatory.",
        })

    timeline.append(
        _timeline_entry(
            "Vendor & BEC Security Agent",
            "vendor_intelligence",
            "CRITICAL BEC / Bank Change Alert" if (bec_check.get("suspicious") or bank_changed) else "Vendor identity & bank details verified",
            bec_check.get("reason", "Domain & bank match"),
            {"bec_check": bec_check, "bank_changed": bank_changed},
        )
    )
    return {
        "bec_check": bec_check,
        "bank_changed": bank_changed,
        "findings": findings,
        "contradictions": contradictions,
        "timeline": timeline,
    }


def hindsight_recall_node(state: InvestigationState) -> Dict[str, Any]:
    timeline = list(state.get("timeline") or [])
    if state.get("mode") == "NO_MEMORY":
        timeline.append(
            _timeline_entry(
                "Hindsight Memory Agent",
                "hindsight_recall",
                "Hindsight Memory DISABLED (No-Memory Baseline Mode)",
                "Running baseline investigation without historical recall or reflection for Memory vs No-Memory comparison.",
                {"mode": "NO_MEMORY"},
            )
        )
        return {
            "hindsight_events": [],
            "memory_assisted": False,
            "memory_conflict_detected": False,
            "memory_reflection": "Hindsight disabled for baseline comparison.",
            "timeline": timeline,
        }

    with db_session() as db:
        inv = db.query(Invoice).filter_by(id=state["invoice_id"]).first()
        cnt = db.query(Contract).filter_by(id=inv.contract_id).first() if inv and inv.contract_id else None
        pol = db.query(ApprovalPolicy).filter_by(org_id=state["org_id"], active=True).order_by(ApprovalPolicy.version.desc()).first()
        query = f"vendor {state['vendor_id']} invoice {inv.invoice_number if inv else ''} discrepancy price damaged bank"
        reflect_out = _run_coro(
            hindsight_service.reflect(
                db,
                org_id=state["org_id"],
                vendor_id=state["vendor_id"],
                query=query,
                current_contract=cnt,
                current_policy=pol,
            )
        )

    memories = reflect_out.get("memories_used", [])
    conflict_detected = bool(reflect_out.get("conflict_detected"))
    events = [
        {
            "operation": "RECALL_AND_REFLECT",
            "backend": reflect_out.get("backend"),
            "memories_count": len(memories),
            "memories": memories,
            "conflicts": reflect_out.get("conflicts", []),
            "reflection": reflect_out.get("reflection", ""),
        }
    ]
    timeline.append(
        _timeline_entry(
            "Hindsight Memory Agent",
            "hindsight_recall",
            f"Recalled {len(memories)} historical incident(s) ({reflect_out.get('backend')})",
            reflect_out.get("reflection", ""),
            {"memories_count": len(memories), "conflict_detected": conflict_detected},
        )
    )
    return {
        "hindsight_events": events,
        "memory_assisted": len(memories) > 0,
        "memory_conflict_detected": conflict_detected,
        "memory_reflection": reflect_out.get("reflection", ""),
        "timeline": timeline,
    }


def graph_relationship_node(state: InvestigationState) -> Dict[str, Any]:
    timeline = list(state.get("timeline") or [])
    with db_session() as db:
        inv = db.query(Invoice).filter_by(id=state["invoice_id"]).first()
        rag = graph_service.graphrag_query(
            db,
            org_id=state["org_id"],
            question=f"relationships bank accounts anomalies for vendor {state['vendor_id']} invoice {inv.invoice_number if inv else ''}",
            vendor_id=state["vendor_id"],
        )

    anomalies = rag.get("anomalies", [])
    paths = rag.get("graph_paths", [])
    timeline.append(
        _timeline_entry(
            "Neo4j GraphRAG Agent",
            "graph_relationship_analysis",
            f"Traversed {len(paths)} graph path(s); {len(anomalies)} relationship alert(s)",
            f"Backend: {rag.get('backend')}. " + (anomalies[0]["reason"] if anomalies else "No suspicious cross-vendor entity overlaps found for this vendor."),
            {"backend": rag.get("backend"), "anomalies": anomalies, "paths": paths[:6]},
        )
    )
    return {"graph_findings": anomalies, "graph_paths": paths, "timeline": timeline}


def fraud_investigation_node(state: InvestigationState) -> Dict[str, Any]:
    timeline = list(state.get("timeline") or [])
    findings = list(state.get("findings") or [])
    with db_session() as db:
        inv = db.query(Invoice).filter_by(id=state["invoice_id"]).first()
        vendor = db.query(Vendor).filter_by(id=state["vendor_id"]).first()
        pol = db.query(ApprovalPolicy).filter_by(org_id=state["org_id"], active=True).order_by(ApprovalPolicy.version.desc()).first()
        score_out = compute_priority_and_risk(
            inv,
            findings,
            state.get("bec_check", {}),
            bool(state.get("bank_changed")),
            vendor,
            state.get("graph_findings", []),
        )
        disputed = Decimal(state.get("validation_result", {}).get("disputed_amount", "0.00"))
        threshold = pol.discrepancy_escalation_threshold if pol else Decimal("50000.00")
        over_auto_limit = bool(inv and pol and inv.total_amount >= pol.auto_approve_limit)

    requires_hitl = bool(
        findings
        or state.get("bec_check", {}).get("suspicious")
        or state.get("bank_changed")
        or state.get("memory_conflict_detected")
        or disputed >= threshold
        or over_auto_limit
    )
    req_role = "CFO" if (state.get("bec_check", {}).get("suspicious") or state.get("bank_changed") or score_out["risk_score"] >= 80) else "AP_MANAGER"

    timeline.append(
        _timeline_entry(
            "Fraud & Forensics Investigation Agent",
            "risk_assessment",
            f"Risk {score_out['risk_score']}/100 | Priority {score_out['priority_score']}/100",
            score_out["priority_explanation"],
            {"requires_human_approval": requires_hitl, "required_role": req_role, "contradictions_count": len(state.get("contradictions") or [])},
        )
    )
    return {
        "risk_score": score_out["risk_score"],
        "priority_score": score_out["priority_score"],
        "priority_explanation": score_out["priority_explanation"],
        "requires_human_approval": requires_hitl,
        "required_role": req_role,
        "timeline": timeline,
    }


def resolution_proposal_node(state: InvestigationState) -> Dict[str, Any]:
    timeline = list(state.get("timeline") or [])
    findings = list(state.get("findings") or [])
    val_res = state.get("validation_result") or {}
    client = ERPMSPClient()
    created_exc_ids: List[str] = []
    drafted_email_id: Optional[str] = None
    voice_call_id: Optional[str] = None

    with db_session() as db:
        inv = db.query(Invoice).filter_by(id=state["invoice_id"]).first()
        vendor = db.query(Vendor).filter_by(id=state["vendor_id"]).first()
        inv_num = inv.invoice_number if inv else state["invoice_id"]
        vendor_email = vendor.approved_email if vendor else ""
        vendor_name = vendor.name if vendor else state["vendor_id"]

    async def _propose_mcp():
        nonlocal drafted_email_id
        for f in findings:
            ex = await client.call_tool(
                "create_exception_case",
                {
                    "invoice_id": state["invoice_id"],
                    "vendor_id": state["vendor_id"],
                    "category": f.get("category", "DISCREPANCY"),
                    "severity": f.get("severity", "HIGH"),
                    "title": f.get("title", "AP Exception"),
                    "description": f.get("detail", ""),
                    "disputed_amount": str(f.get("disputed_amount", "0.00")),
                    "expected_value": str(f.get("expected_value", "")),
                    "actual_value": str(f.get("actual_value", "")),
                    "investigation_id": state["investigation_id"],
                    "org_id": state["org_id"],
                },
            )
            if ex.get("exception_id"):
                created_exc_ids.append(ex["exception_id"])

        # Draft clarification email for contract price mismatch or damaged goods
        if any(f.get("category") in ("CONTRACT_PRICE_MISMATCH", "DAMAGED_GOODS") for f in findings):
            subj = f"Clarification & Credit Note Request: {inv_num} ({vendor_name})"
            body = (
                f"Dear {vendor_name} Billing Team,\n\n"
                f"During our automated 3-way and contract audit of invoice {inv_num}, we identified:\n"
                + "\n".join(f"- {f.get('title')}: {f.get('detail')}" for f in findings)
                + f"\n\nRecommended settlement for verified/accepted items: INR {Decimal(val_res.get('recommended_payable_amount', '0.00')):,.2f}.\n"
                "Please issue a revised invoice or Credit Note for the disputed variance.\n\nRegards,\nAcme Enterprise Accounts Payable"
            )
            eml = await client.call_tool(
                "draft_vendor_email",
                {
                    "vendor_id": state["vendor_id"],
                    "invoice_id": state["invoice_id"],
                    "investigation_id": state["investigation_id"],
                    "recipient_email": vendor_email,
                    "subject": subj,
                    "body": body,
                    "org_id": state["org_id"],
                },
            )
            drafted_email_id = eml.get("email_id")

    _run_coro(_propose_mcp())

    # If BEC / Bank change detected, stage a VoiceVerificationCall awaiting authorized human initiation
    if state.get("bec_check", {}).get("suspicious") or state.get("bank_changed"):
        with db_session() as db:
            vendor = db.query(Vendor).filter_by(id=state["vendor_id"]).first()
            if vendor:
                digits = "".join(c for c in vendor.trusted_contact_phone if c.isdigit())
                vvc = VoiceVerificationCall(
                    id=f"VVC-{uuid.uuid4().hex[:8].upper()}",
                    org_id=state["org_id"],
                    vendor_id=vendor.id,
                    investigation_id=state["investigation_id"],
                    trusted_contact_name=vendor.trusted_contact_name,
                    trusted_contact_phone_masked=f"******{digits[-4:]}" if len(digits) >= 4 else "****",
                    provider_mode="TWILIO_LIVE" if (settings.twilio_account_sid and settings.twilio_auth_token) else "SIMULATED_MODE",
                    status="AWAITING_HUMAN_INITIATION",
                    script_text=(
                        f"Verify whether {vendor.name} authorized a settlement bank change. "
                        "Do NOT reveal existing confidential bank account numbers."
                    ),
                    outcome_notes="Prepared by Fraud Agent; requires authorized CFO/AP Manager click to initiate call.",
                )
                db.add(vvc)
                voice_call_id = vvc.id

    proposal = {
        "recommended_payable_amount": val_res.get("recommended_payable_amount", "0.00"),
        "disputed_amount": val_res.get("disputed_amount", "0.00"),
        "payment_hold_recommended": bool(state.get("bec_check", {}).get("suspicious") or state.get("bank_changed") or findings),
        "partial_payment_recommended": any(f.get("category") == "DAMAGED_GOODS" for f in findings),
        "debit_adjustment_proposed": val_res.get("disputed_amount", "0.00") if findings else "0.00",
        "drafted_email_id": drafted_email_id,
        "voice_verification_call_id": voice_call_id,
        "early_payment_opportunity": val_res.get("early_payment_opportunity"),
        "summary": (
            "HOLD PAYMENT & ESCALATE: BEC/Bank change security alert."
            if (state.get("bec_check", {}).get("suspicious") or state.get("bank_changed"))
            else (
                f"Recommend partial/adjusted settlement INR {Decimal(val_res.get('recommended_payable_amount', '0.00')):,.2f} "
                f"(Hold/Dispute INR {Decimal(val_res.get('disputed_amount', '0.00')):,.2f})."
                if findings
                else "All checks passed; ready for standard approval."
            )
        ),
    }

    mcp_trace = list(state.get("mcp_trace") or []) + client.trace
    timeline.append(
        _timeline_entry(
            "Resolution Proposal Agent",
            "resolution_proposal",
            "Prepared evidence-based resolution proposal",
            proposal["summary"],
            {"exception_ids": created_exc_ids, "drafted_email_id": drafted_email_id, "voice_call_id": voice_call_id},
        )
    )
    return {
        "mcp_trace": mcp_trace,
        "created_exception_ids": created_exc_ids,
        "drafted_email_id": drafted_email_id,
        "voice_call_id": voice_call_id,
        "resolution_proposal": proposal,
        "summary": proposal["summary"],
        "timeline": timeline,
    }


def _route_after_proposal(state: InvestigationState) -> str:
    return "human_approval_node" if state.get("requires_human_approval") else "verified_action_node"


def human_approval_node(state: InvestigationState) -> Dict[str, Any]:
    timeline = list(state.get("timeline") or [])
    client = ERPMSPClient()
    req_id = state.get("approval_request_id")

    if not req_id:
        async def _req():
            return await client.call_tool(
                "request_human_review",
                {
                    "investigation_id": state["investigation_id"],
                    "invoice_id": state["invoice_id"],
                    "thread_id": state["thread_id"],
                    "required_role": state.get("required_role", "AP_MANAGER"),
                    "reason": state.get("summary") or "Human authorization required by policy",
                    "disputed_amount": str(state.get("validation_result", {}).get("disputed_amount", "0.00")),
                    "proposed_action_json": json.dumps(state.get("resolution_proposal", {})),
                    "exception_id": (state.get("created_exception_ids") or [""])[0],
                    "org_id": state["org_id"],
                },
            )

        res = _run_coro(_req())
        req_id = res.get("approval_request_id")
        with db_session() as db:
            inv = db.query(Invoice).filter_by(id=state["invoice_id"]).first()
            if inv:
                inv.status = "WAITING_APPROVAL"
                inv.payment_status = "ON_HOLD"
        timeline.append(
            _timeline_entry(
                "Human-in-the-Loop Gate",
                "human_approval_interrupt",
                f"Workflow PAUSED — Waiting for {state.get('required_role', 'AP_MANAGER')} approval",
                f"Approval request {req_id} created. Checkpoint persisted to thread '{state['thread_id']}'.",
                {"approval_request_id": req_id, "required_role": state.get("required_role", "AP_MANAGER")},
            )
        )
        _persist_run_snapshot({**state, "approval_request_id": req_id, "timeline": timeline}, "WAITING_HUMAN")

    # LangGraph native interrupt() — suspends graph cleanly until resumed via Command(resume=...)
    human_payload = interrupt({
        "approval_request_id": req_id,
        "invoice_id": state["invoice_id"],
        "required_role": state.get("required_role", "AP_MANAGER"),
        "reason": state.get("summary"),
        "proposal": state.get("resolution_proposal"),
    })

    timeline.append(
        _timeline_entry(
            "Human Reviewer Decision",
            "human_resumed",
            f"Resumed by {human_payload.get('reviewer', 'Reviewer')} ({human_payload.get('decision')})",
            human_payload.get("comment") or "Decision recorded; resuming LangGraph workflow.",
            human_payload,
        )
    )
    return {
        "approval_request_id": req_id,
        "human_decision": human_payload,
        "mcp_trace": list(state.get("mcp_trace") or []) + client.trace,
        "timeline": timeline,
    }


def verified_action_node(state: InvestigationState) -> Dict[str, Any]:
    timeline = list(state.get("timeline") or [])
    client = ERPMSPClient()
    hd = state.get("human_decision") or {"decision": "APPROVED", "reviewer": "Policy Auto-Check", "reviewer_role": "AP_MANAGER", "comment": "Within auto-approval tolerance"}
    decision = hd.get("decision", "APPROVED")
    reviewer = hd.get("reviewer", "AP Manager")
    role = hd.get("reviewer_role", "AP_MANAGER")
    req_id = state.get("approval_request_id")

    async def _act():
        if req_id:
            await client.call_tool(
                "record_reviewer_decision",
                {
                    "approval_request_id": req_id,
                    "decision": decision,
                    "reviewer": reviewer,
                    "comment": hd.get("comment", ""),
                    "org_id": state["org_id"],
                    "actor_role": role,
                },
            )
            if decision == "APPROVED" and role in ("AP_MANAGER", "CFO"):
                val_res = state.get("validation_result") or {}
                if not (state.get("bec_check", {}).get("suspicious") or state.get("bank_changed")):
                    await client.call_tool(
                        "prepare_payment_adjustment",
                        {
                            "invoice_id": state["invoice_id"],
                            "recommended_payable_amount": str(val_res.get("recommended_payable_amount", "0.00")),
                            "disputed_hold_amount": str(val_res.get("disputed_amount", "0.00")),
                            "human_authorization_id": req_id,
                            "reviewer": reviewer,
                            "org_id": state["org_id"],
                            "actor_role": role,
                        },
                    )

    _run_coro(_act())

    with db_session() as db:
        inv = db.query(Invoice).filter_by(id=state["invoice_id"]).first()
        if inv:
            if decision in ("REJECTED", "ESCALATED") or state.get("bec_check", {}).get("suspicious") or state.get("bank_changed"):
                inv.status = "ON_HOLD" if decision != "REJECTED" else "REJECTED"
                inv.payment_status = "ON_HOLD"
            elif decision == "MORE_EVIDENCE":
                inv.status = "DISPUTED"
                inv.payment_status = "ON_HOLD"
            elif decision in ("APPROVED", "FALSE_POSITIVE"):
                inv.status = "APPROVED"
                if inv.payment_status == "NOT_SCHEDULED":
                    inv.payment_status = "SCHEDULED"

        for eid in state.get("created_exception_ids") or []:
            ex = db.query(ExceptionCase).filter_by(id=eid).first()
            if ex:
                ex.status = (
                    "RESOLVED" if decision == "APPROVED"
                    else ("FALSE_POSITIVE" if decision == "FALSE_POSITIVE"
                    else ("ESCALATED" if decision == "ESCALATED" else "REJECTED"))
                )
                ex.resolved_by = reviewer
                ex.resolution_notes = hd.get("comment", "")
                ex.resolved_at = dt.datetime.now(dt.timezone.utc)

    timeline.append(
        _timeline_entry(
            "Verified Execution Agent",
            "verified_action",
            f"Executed human-authorized action ({decision})",
            "Updated ERP exception/invoice status safely. Zero autonomous fund transfers or unverified master bank edits performed.",
            {"decision": decision, "reviewer": reviewer},
        )
    )
    return {"mcp_trace": list(state.get("mcp_trace") or []) + client.trace, "final_status": "COMPLETED" if decision != "REJECTED" else "REJECTED", "timeline": timeline}


def hindsight_retain_node(state: InvestigationState) -> Dict[str, Any]:
    timeline = list(state.get("timeline") or [])
    if state.get("mode") == "NO_MEMORY":
        return {"timeline": timeline}

    hd = state.get("human_decision") or {"decision": "APPROVED", "reviewer": "AP Manager", "comment": ""}
    val_res = state.get("validation_result") or {}
    findings = state.get("findings") or []
    cat = findings[0].get("category", "CLEAN_MATCH") if findings else "CLEAN_MATCH"

    with db_session() as db:
        inv = db.query(Invoice).filter_by(id=state["invoice_id"]).first()
        inv_num = inv.invoice_number if inv else state["invoice_id"]
        contract_ref = inv.contract_id if inv else None
        content = (
            f"Verified Resolution for {inv_num} (Vendor {state['vendor_id']}): "
            f"Category={cat}; Disputed=INR {val_res.get('disputed_amount', '0.00')}; "
            f"Recommended Payable=INR {val_res.get('recommended_payable_amount', '0.00')}; "
            f"Decision={hd.get('decision')} by {hd.get('reviewer')} ({hd.get('comment', '')})."
        )
        retained = _run_coro(
            hindsight_service.retain(
                db,
                org_id=state["org_id"],
                vendor_id=state["vendor_id"],
                content=content,
                memory_type="VERIFIED_RESOLUTION" if hd.get("decision") != "FALSE_POSITIVE" else "FALSE_POSITIVE_FEEDBACK",
                source_invoice_id=inv_num,
                source_contract_ref=contract_ref,
                verified=True,
                metadata={
                    "vendor_id": state["vendor_id"],
                    "invoice_id": inv_num,
                    "exception_category": cat,
                    "reviewer_decision": hd.get("decision"),
                    "disputed_amount": val_res.get("disputed_amount", "0.00"),
                },
            )
        )

    events = list(state.get("hindsight_events") or []) + [retained]
    timeline.append(
        _timeline_entry(
            "Hindsight Learning Agent",
            "hindsight_retention",
            f"Retained verified outcome in Hindsight bank '{retained['bank_id']}'",
            content,
            retained,
        )
    )
    return {"hindsight_events": events, "timeline": timeline}


def audit_update_node(state: InvestigationState) -> Dict[str, Any]:
    timeline = list(state.get("timeline") or [])
    hd = state.get("human_decision") or {"decision": "AUTO_APPROVED", "reviewer": "System"}
    chain = [
        {"stage": "1. Original Documents", "detail": f"{len(state.get('doc_extraction_results') or [])} parsed document(s)"},
        {"stage": "2. Extracted Fields & BBoxes", "detail": f"{sum(len(r.get('fields', [])) for r in (state.get('doc_extraction_results') or []))} grounded field(s)"},
        {"stage": "3. Deterministic Validation", "detail": f"Disputed INR {state.get('validation_result', {}).get('disputed_amount', '0.00')}"},
        {"stage": "4. Hindsight Memory", "detail": state.get("memory_reflection", "")[:180]},
        {"stage": "5. Graph Relationship Evidence", "detail": f"{len(state.get('graph_findings') or [])} anomaly(ies)"},
        {"stage": "6. Risk & Contradiction Assessment", "detail": f"Risk {state.get('risk_score', 0)}/100 ({len(state.get('contradictions') or [])} contradictions)"},
        {"stage": "7. Human Decision", "detail": f"{hd.get('decision')} by {hd.get('reviewer')}"},
        {"stage": "8. Final Resolution & Retention", "detail": state.get("summary", "")},
    ]
    timeline.append(
        _timeline_entry(
            "Audit & Forensic Chain Agent",
            "audit_update",
            "Committed immutable forensic evidence chain",
            "All 8 forensic chain stages linked to source records and persisted.",
            {"forensic_stages": len(chain)},
        )
    )
    with db_session() as db:
        db.add(
            AuditEvent(
                id=f"AUD-{uuid.uuid4().hex[:10].upper()}",
                org_id=state["org_id"],
                entity_type="INVESTIGATION",
                entity_id=state["investigation_id"],
                action="INVESTIGATION_WORKFLOW_COMPLETED",
                actor=hd.get("reviewer", "SYSTEM"),
                actor_role=hd.get("reviewer_role", "SYSTEM_AGENT"),
                details_json={"invoice_id": state["invoice_id"], "final_status": state.get("final_status", "COMPLETED"), "risk_score": state.get("risk_score", 0)},
            )
        )
    final_state = {**state, "forensic_chain": chain, "timeline": timeline}
    _persist_run_snapshot(final_state, state.get("final_status", "COMPLETED"))
    return {"forensic_chain": chain, "timeline": timeline}


# ---------------------------------------------------------------------------
# Graph Compilation & Persistent Checkpoint Runner
# ---------------------------------------------------------------------------

def _build_graph(checkpointer):
    builder = StateGraph(InvestigationState)
    builder.add_node("document_intelligence_node", document_intelligence_node)
    builder.add_node("mcp_retrieval_node", mcp_retrieval_node)
    builder.add_node("financial_validation_node", financial_validation_node)
    builder.add_node("vendor_intelligence_node", vendor_intelligence_node)
    builder.add_node("hindsight_recall_node", hindsight_recall_node)
    builder.add_node("graph_relationship_node", graph_relationship_node)
    builder.add_node("fraud_investigation_node", fraud_investigation_node)
    builder.add_node("resolution_proposal_node", resolution_proposal_node)
    builder.add_node("human_approval_node", human_approval_node)
    builder.add_node("verified_action_node", verified_action_node)
    builder.add_node("hindsight_retain_node", hindsight_retain_node)
    builder.add_node("audit_update_node", audit_update_node)

    builder.add_edge(START, "document_intelligence_node")
    builder.add_edge("document_intelligence_node", "mcp_retrieval_node")
    builder.add_edge("mcp_retrieval_node", "financial_validation_node")
    builder.add_edge("financial_validation_node", "vendor_intelligence_node")
    builder.add_edge("vendor_intelligence_node", "hindsight_recall_node")
    builder.add_edge("hindsight_recall_node", "graph_relationship_node")
    builder.add_edge("graph_relationship_node", "fraud_investigation_node")
    builder.add_edge("fraud_investigation_node", "resolution_proposal_node")
    builder.add_conditional_edges(
        "resolution_proposal_node",
        _route_after_proposal,
        {"human_approval_node": "human_approval_node", "verified_action_node": "verified_action_node"},
    )
    builder.add_edge("human_approval_node", "verified_action_node")
    builder.add_edge("verified_action_node", "hindsight_retain_node")
    builder.add_edge("hindsight_retain_node", "audit_update_node")
    builder.add_edge("audit_update_node", END)

    return builder.compile(checkpointer=checkpointer)


def _with_checkpointer(fn):
    if settings.is_postgres:
        from langgraph.checkpoint.postgres import PostgresSaver

        with PostgresSaver.from_conn_string(settings.effective_database_url.replace("+psycopg", "")) as cp:
            cp.setup()
            return fn(_build_graph(cp))
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DATA_DIR / "langgraph_checkpoints.db"), check_same_thread=False)
    try:
        cp = SqliteSaver(conn)
        return fn(_build_graph(cp))
    finally:
        conn.close()


def start_investigation(
    db: Session,
    invoice_id: str,
    mode: str = "STANDARD",
    actor: str = "AP Analyst",
    actor_role: str = "AP_ANALYST",
) -> InvestigationRun:
    inv = db.query(Invoice).filter_by(id=invoice_id).first()
    if not inv:
        raise ValueError(f"Invoice {invoice_id} not found")

    inv_run_id = f"INVRUN-{uuid.uuid4().hex[:8].upper()}"
    thread_id = f"thr-{invoice_id}-{uuid.uuid4().hex[:8]}"
    run = InvestigationRun(
        id=inv_run_id,
        org_id=inv.org_id,
        invoice_id=inv.id,
        thread_id=thread_id,
        mode=mode,
        status="RUNNING",
    )
    db.add(run)
    db.commit()

    initial_state: InvestigationState = {
        "investigation_id": inv_run_id,
        "org_id": inv.org_id,
        "invoice_id": inv.id,
        "vendor_id": inv.vendor_id,
        "thread_id": thread_id,
        "mode": mode,
        "actor": actor,
        "actor_role": actor_role,
        "timeline": [],
        "mcp_trace": [],
        "findings": [],
        "contradictions": [],
        "hindsight_events": [],
        "started_at_ms": int(time.time() * 1000),
    }

    def _exec(graph):
        config = {"configurable": {"thread_id": thread_id}}
        graph.invoke(initial_state, config)
        return graph.get_state(config)

    _with_checkpointer(_exec)
    db.expire_all()
    return db.query(InvestigationRun).filter_by(id=inv_run_id).first()


def resume_investigation(
    db: Session,
    thread_id: str,
    decision: str,
    reviewer: str,
    reviewer_role: str,
    comment: str = "",
) -> InvestigationRun:
    run = db.query(InvestigationRun).filter_by(thread_id=thread_id).first()
    if not run:
        raise ValueError(f"Investigation thread '{thread_id}' not found")

    # Enforce role permissions before resuming
    pending_req = (
        db.query(HumanApprovalRequest)
        .filter_by(thread_id=thread_id, status="PENDING")
        .order_by(HumanApprovalRequest.created_at.desc())
        .first()
    )
    if pending_req and pending_req.required_role == "CFO" and reviewer_role != "CFO":
        raise PermissionError(f"This approval requires role CFO (attempted by {reviewer_role}).")

    def _exec(graph):
        config = {"configurable": {"thread_id": thread_id}}
        graph.invoke(
            Command(
                resume={
                    "decision": decision,
                    "reviewer": reviewer,
                    "reviewer_role": reviewer_role,
                    "comment": comment,
                }
            ),
            config,
        )
        return graph.get_state(config)

    _with_checkpointer(_exec)
    db.expire_all()
    return db.query(InvestigationRun).filter_by(thread_id=thread_id).first()
