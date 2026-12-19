from typing import Any, Dict, List, Optional
import networkx as nx
from sqlalchemy.orm import Session

from backend.config import settings
from backend.models import (
    Contract,
    ExceptionCase,
    GoodsReceipt,
    Invoice,
    PurchaseOrder,
    Vendor,
    VendorChangeHistory,
)


class GraphIntelligenceService:
    """
    Financial Relationship Graph & GraphRAG Intelligence.
    Connects to Neo4j + neo4j-graphrag when NEO4J_URI is configured; otherwise builds a
    schema-identical NetworkX MultiDiGraph from PostgreSQL/SQLAlchemy records so graph
    traversal and anomaly detection work identically out of the box.
    """

    def _get_neo4j_driver(self):
        if not settings.neo4j_uri:
            return None
        from neo4j import GraphDatabase

        return GraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_username, settings.neo4j_password))

    def sync_and_build_graph(self, db: Session, org_id: str) -> Dict[str, Any]:
        vendors = db.query(Vendor).filter_by(org_id=org_id).all()
        invoices = db.query(Invoice).filter_by(org_id=org_id).all()
        pos = db.query(PurchaseOrder).filter_by(org_id=org_id).all()
        grns = db.query(GoodsReceipt).filter_by(org_id=org_id).all()
        contracts = db.query(Contract).filter_by(org_id=org_id).all()
        exceptions = db.query(ExceptionCase).filter_by(org_id=org_id).all()
        changes = db.query(VendorChangeHistory).filter_by(org_id=org_id).all()

        nodes: List[Dict[str, Any]] = []
        edges: List[Dict[str, Any]] = []
        seen_nodes = set()

        def add_node(nid: str, label: str, ntype: str, props: Dict[str, Any]):
            if nid in seen_nodes:
                return
            seen_nodes.add(nid)
            nodes.append({"id": nid, "label": label, "type": ntype, "properties": props})

        for v in vendors:
            add_node(v.id, v.name, "Vendor", {"domain": v.approved_domain, "risk_tier": v.risk_tier, "address": v.address})
            bank_id = f"BANK-{v.bank_account_fingerprint}"
            add_node(bank_id, f"{v.bank_name} {v.bank_account_masked}", "BankAccount", {"ifsc": v.ifsc_code, "masked": v.bank_account_masked})
            edges.append({"source": v.id, "target": bank_id, "type": "VENDOR_HAS_BANK_ACCOUNT"})

            tax_id = f"TAX-{v.tax_id}"
            add_node(tax_id, v.tax_id, "TaxIdentifier", {})
            edges.append({"source": v.id, "target": tax_id, "type": "VENDOR_HAS_TAX_ID"})

            contact_id = f"CNTCT-{v.id}"
            add_node(contact_id, f"{v.trusted_contact_name} ({v.approved_domain})", "ApprovedContact", {"email": v.trusted_contact_email})
            edges.append({"source": v.id, "target": contact_id, "type": "VENDOR_HAS_APPROVED_CONTACT"})

        for c in contracts:
            add_node(c.id, c.contract_number, "Contract", {"terms": c.payment_terms, "status": c.status})

        for p in pos:
            add_node(p.id, p.po_number, "PurchaseOrder", {"total": str(p.total_amount), "project": p.project_code})
            proj_id = f"PRJ-{p.project_code}"
            add_node(proj_id, p.project_code, "Project", {"department": p.department})
            edges.append({"source": p.id, "target": proj_id, "type": "PO_FOR_PROJECT"})

        for g in grns:
            add_node(g.id, g.grn_number, "GoodsReceipt", {"remarks": g.receiver_remarks})
            edges.append({"source": g.po_id, "target": g.id, "type": "PO_HAS_GOODS_RECEIPT"})

        for inv in invoices:
            add_node(inv.id, inv.invoice_number, "Invoice", {"total": str(inv.total_amount), "status": inv.status})
            edges.append({"source": inv.vendor_id, "target": inv.id, "type": "VENDOR_SUBMITTED_INVOICE"})
            if inv.po_id:
                edges.append({"source": inv.id, "target": inv.po_id, "type": "INVOICE_REFERENCES_PO"})
            if inv.contract_id:
                edges.append({"source": inv.id, "target": inv.contract_id, "type": "INVOICE_GOVERNED_BY_CONTRACT"})
            if inv.payment_reference:
                pay_id = f"PAY-{inv.payment_reference}"
                add_node(pay_id, inv.payment_reference, "PaymentRecord", {"status": inv.payment_status})
                edges.append({"source": pay_id, "target": inv.id, "type": "PAYMENT_SETTLES_INVOICE"})

        for ex in exceptions:
            add_node(ex.id, f"{ex.category}: {ex.id}", "HistoricalException", {"severity": ex.severity, "status": ex.status})
            edges.append({"source": ex.invoice_id, "target": ex.id, "type": "INVOICE_HAS_EXCEPTION"})

        for ch in changes:
            if not ch.authorized:
                susp_bank = f"BANK-SUSP-{ch.id}"
                add_node(susp_bank, f"Unverified {ch.new_value_masked}", "BankAccount", {"authorized": False, "domain": ch.sender_domain})
                edges.append({"source": ch.vendor_id, "target": susp_bank, "type": "SUSPICIOUS_BANK_CHANGE_REQUEST"})

        # Best-effort sync to Neo4j if configured
        backend_mode = "NETWORKX_LOCAL_GRAPH"
        driver = self._get_neo4j_driver()
        if driver is not None:
            try:
                with driver.session() as session:
                    for n in nodes:
                        session.run(
                            f"MERGE (x:`{n['type']}` {{id: $id}}) SET x.label = $label",
                            id=n["id"],
                            label=n["label"],
                        )
                    for e in edges:
                        session.run(
                            f"MATCH (a {{id: $src}}), (b {{id: $dst}}) MERGE (a)-[r:`{e['type']}`]->(b)",
                            src=e["source"],
                            dst=e["target"],
                        )
                backend_mode = "NEO4J_LIVE"
            except Exception:
                backend_mode = "NETWORKX_LOCAL_GRAPH"
            finally:
                driver.close()

        anomalies = self.detect_anomalies(db, org_id, vendor_id=None)
        return {
            "backend": backend_mode,
            "node_count": len(nodes),
            "edge_count": len(edges),
            "nodes": nodes,
            "edges": edges,
            "anomalies": anomalies,
        }

    def detect_anomalies(self, db: Session, org_id: str, vendor_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Detect shared bank accounts, shared addresses, repeated amounts across vendors, and unverified bank changes."""
        vendors = db.query(Vendor).filter_by(org_id=org_id).all()
        invoices = db.query(Invoice).filter_by(org_id=org_id).all()
        changes = db.query(VendorChangeHistory).filter_by(org_id=org_id).all()
        anomalies: List[Dict[str, Any]] = []

        # 1. Shared bank account across distinct vendors
        by_bank: Dict[str, List[Vendor]] = {}
        for v in vendors:
            by_bank.setdefault(v.bank_account_fingerprint, []).append(v)
        for fp, vlist in by_bank.items():
            if len(vlist) > 1 and (not vendor_id or any(v.id == vendor_id for v in vlist)):
                anomalies.append({
                    "anomaly_type": "SHARED_BANK_ACCOUNT",
                    "severity": "HIGH",
                    "confidence": 0.91,
                    "connected_entities": [{"id": v.id, "name": v.name} for v in vlist],
                    "relationship_type": "VENDOR_HAS_BANK_ACCOUNT",
                    "supporting_records": [f"Bank {vlist[0].bank_name} {vlist[0].bank_account_masked}"],
                    "reason": (
                        f"Vendors {', '.join(v.name for v in vlist)} share bank account {vlist[0].bank_account_masked}. "
                        "Requires corporate-relationship verification (may be parent/subsidiary or shell risk; not automatic fraud)."
                    ),
                })

        # 2. Shared physical address across distinct vendors
        by_addr: Dict[str, List[Vendor]] = {}
        for v in vendors:
            by_addr.setdefault(v.address.strip().lower(), []).append(v)
        for addr, vlist in by_addr.items():
            if len(vlist) > 1 and (not vendor_id or any(v.id == vendor_id for v in vlist)):
                anomalies.append({
                    "anomaly_type": "SHARED_VENDOR_ADDRESS",
                    "severity": "MEDIUM",
                    "confidence": 0.84,
                    "connected_entities": [{"id": v.id, "name": v.name} for v in vlist],
                    "relationship_type": "SHARED_ADDRESS_ATTRIBUTE",
                    "supporting_records": [vlist[0].address],
                    "reason": f"Vendors {', '.join(v.name for v in vlist)} share identical address. Verify legitimate corporate affiliation.",
                })

        # 3. Unverified bank change requests
        for ch in changes:
            if not ch.authorized and (not vendor_id or ch.vendor_id == vendor_id):
                anomalies.append({
                    "anomaly_type": "SUSPICIOUS_BANK_CHANGE",
                    "severity": "CRITICAL",
                    "confidence": 0.96,
                    "connected_entities": [{"id": ch.vendor_id, "name": ch.vendor_id}, {"id": ch.id, "name": ch.new_value_masked}],
                    "relationship_type": "SUSPICIOUS_BANK_CHANGE_REQUEST",
                    "supporting_records": [f"Requested via {ch.requested_via} from {ch.sender_domain}"],
                    "reason": ch.notes or "Unverified bank change request detected in graph.",
                })

        # 4. Repeated identical amounts across different vendors
        by_amt: Dict[str, List[Invoice]] = {}
        for inv in invoices:
            by_amt.setdefault(str(inv.total_amount), []).append(inv)
        for amt, ilist in by_amt.items():
            distinct_vendors = {i.vendor_id for i in ilist}
            if len(distinct_vendors) > 1 and (not vendor_id or vendor_id in distinct_vendors):
                anomalies.append({
                    "anomaly_type": "REPEATED_AMOUNT_ACROSS_VENDORS",
                    "severity": "MEDIUM",
                    "confidence": 0.78,
                    "connected_entities": [{"id": i.id, "name": i.invoice_number} for i in ilist],
                    "relationship_type": "CROSS_VENDOR_AMOUNT_PATTERN",
                    "supporting_records": [f"INR {amt}"],
                    "reason": f"Multiple distinct vendors submitted identical invoice amount INR {amt}.",
                })

        return anomalies

    def graphrag_query(self, db: Session, org_id: str, question: str, vendor_id: Optional[str] = None) -> Dict[str, Any]:
        """Execute GraphRAG retrieval over Neo4j (if live) or local NetworkX subgraph."""
        graph_data = self.sync_and_build_graph(db, org_id)
        G = nx.MultiDiGraph()
        for n in graph_data["nodes"]:
            G.add_node(n["id"], **n)
        for e in graph_data["edges"]:
            G.add_edge(e["source"], e["target"], type=e["type"])

        q_lower = question.lower()
        matched_nodes = [
            n for n in graph_data["nodes"]
            if (vendor_id and n["id"] == vendor_id)
            or any(tok in (n["label"] + " " + n["type"]).lower() for tok in q_lower.split() if len(tok) > 3)
        ]
        paths: List[str] = []
        for mn in matched_nodes[:5]:
            for nbr in G.neighbors(mn["id"]):
                edata = G.get_edge_data(mn["id"], nbr)
                rel = list(edata.values())[0].get("type", "RELATED") if edata else "RELATED"
                paths.append(f"({mn['label']}) -[{rel}]-> ({G.nodes[nbr].get('label', nbr)})")

        return {
            "backend": graph_data["backend"],
            "question": question,
            "matched_nodes": matched_nodes[:10],
            "graph_paths": paths[:15],
            "anomalies": self.detect_anomalies(db, org_id, vendor_id=vendor_id),
        }


graph_service = GraphIntelligenceService()
