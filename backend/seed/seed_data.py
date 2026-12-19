import datetime as dt
import hashlib
from decimal import Decimal
from sqlalchemy.orm import Session

from backend.config import settings
from backend.models import (
    ApprovalPolicy,
    AuditEvent,
    Contract,
    DocumentRecord,
    EmailMessage,
    ExceptionCase,
    ExtractedField,
    FieldCorrection,
    GoodsReceipt,
    GoodsReceiptItem,
    HindsightLocalMemory,
    HumanApprovalRequest,
    InvestigationRun,
    Invoice,
    InvoiceLineItem,
    Organization,
    PurchaseOrder,
    PurchaseOrderItem,
    Vendor,
    VendorChangeHistory,
    VoiceVerificationCall,
)
from backend.seed.synthetic_docs import (
    generate_additional_docs,
    generate_scenario_a_docs,
    generate_scenario_b_docs,
    generate_scenario_c_docs,
)


def _fp(val: str) -> str:
    return hashlib.sha256(val.encode("utf-8")).hexdigest()[:16]


def seed_all(db: Session, force: bool = False) -> dict:
    """Seed realistic enterprise ERP data, synthetic visual documents, and 3 signature scenarios."""
    existing = db.query(Organization).filter_by(id=settings.default_org_id).first()
    if existing and not force:
        return {"seeded": False, "message": "Database already seeded"}

    if force:
        # Clean reset in dependency-safe order
        for model in [
            HindsightLocalMemory,
            AuditEvent,
            VoiceVerificationCall,
            HumanApprovalRequest,
            EmailMessage,
            ExceptionCase,
            InvestigationRun,
            FieldCorrection,
            InvoiceLineItem,
            Invoice,
            GoodsReceiptItem,
            GoodsReceipt,
            PurchaseOrderItem,
            PurchaseOrder,
            Contract,
            ExtractedField,
            DocumentRecord,
            VendorChangeHistory,
            Vendor,
            ApprovalPolicy,
            Organization,
        ]:
            db.query(model).delete()
        db.commit()

    org_id = settings.default_org_id
    db.add(Organization(id=org_id, name="Acme Enterprise Operations Pvt Ltd", default_currency="INR"))
    db.flush()

    # Approval Policy v1 & active v2 (supports Policy Drift Detector!)
    db.add(
        ApprovalPolicy(
            id="POL-V1",
            org_id=org_id,
            version=1,
            name="FY2025 Standard AP Control Policy",
            auto_approve_limit=Decimal("50000.00"),
            manager_approval_limit=Decimal("250000.00"),
            cfo_approval_limit=Decimal("1000000.00"),
            discrepancy_escalation_threshold=Decimal("25000.00"),
            price_variance_tolerance_pct=Decimal("2.00"),
            qty_variance_tolerance_pct=Decimal("0.00"),
            require_voice_for_bank_change=False,
            active=False,
            effective_from=dt.date(2025, 1, 1),
            notes="Superseded policy: had 2% price tolerance and no mandatory voice verification.",
        )
    )
    db.add(
        ApprovalPolicy(
            id="POL-V2",
            org_id=org_id,
            version=2,
            name="FY2026 Zero-Trust AP & BEC Control Policy",
            auto_approve_limit=Decimal("100000.00"),
            manager_approval_limit=Decimal("500000.00"),
            cfo_approval_limit=Decimal("1500000.00"),
            discrepancy_escalation_threshold=Decimal("50000.00"),
            price_variance_tolerance_pct=Decimal("0.50"),
            qty_variance_tolerance_pct=Decimal("0.00"),
            require_voice_for_bank_change=True,
            active=True,
            effective_from=dt.date(2026, 1, 1),
            notes="Tightened price tolerance to 0.50%, ₹50,000 discrepancy escalation, mandatory trusted-contact voice verification for bank changes.",
        )
    )

    # Vendors
    vendors = [
        Vendor(
            id="VND-APEX-01",
            org_id=org_id,
            name="Apex Electronics Pvt Ltd",
            vendor_code="APEX-001",
            approved_domain="apexelectronics.in",
            approved_email="ar@apexelectronics.in",
            address="42 Tech Park Phase II, Electronic City, Bengaluru 560100",
            tax_id="29AABCA7712M1Z4",
            bank_name="State Bank of India",
            bank_account_masked="****3319",
            bank_account_fingerprint=_fp("SBI-0004412-3319"),
            ifsc_code="SBIN0004412",
            trusted_contact_name="Kavita Iyer",
            trusted_contact_role="Head of Receivables",
            trusted_contact_phone="+91-98450-22110",
            trusted_contact_email="kavita.iyer@apexelectronics.in",
            risk_tier="MEDIUM",
            total_spend_ytd=Decimal("6400000.00"),
            recurring_exception_count=1,
        ),
        Vendor(
            id="VND-NEXUS-02",
            org_id=org_id,
            name="Nexus Cloud Components Ltd",
            vendor_code="NEXUS-002",
            approved_domain="vendor-billing.com",
            approved_email="accounts@vendor-billing.com",
            address="88 Cyber Towers, HITEC City, Hyderabad 500081",
            tax_id="36AABCN9921L1Z9",
            bank_name="HDFC Bank",
            bank_account_masked="****4821",
            bank_account_fingerprint=_fp("HDFC-0001234-4821"),
            ifsc_code="HDFC0001234",
            trusted_contact_name="Rajesh Menon",
            trusted_contact_role="VP Finance",
            trusted_contact_phone="+91-98765-43210",
            trusted_contact_email="rajesh.menon@vendor-billing.com",
            risk_tier="HIGH",
            total_spend_ytd=Decimal("3250000.00"),
            recurring_exception_count=0,
        ),
        Vendor(
            id="VND-ABC-03",
            org_id=org_id,
            name="ABC Technologies Ltd",
            vendor_code="ABC-003",
            approved_domain="abctech.co.in",
            approved_email="billing@abctech.co.in",
            address="14 Innovation Crescent, Electronic City, Bengaluru 560100",
            tax_id="29AABCA1109K1Z2",
            bank_name="Axis Bank",
            bank_account_masked="****7102",
            bank_account_fingerprint=_fp("UTIB-0000511-7102"),
            ifsc_code="UTIB0000511",
            trusted_contact_name="Anand Kulkarni",
            trusted_contact_role="Commercial Director",
            trusted_contact_phone="+91-98801-55443",
            trusted_contact_email="anand.k@abctech.co.in",
            risk_tier="MEDIUM",
            total_spend_ytd=Decimal("1850000.00"),
            recurring_exception_count=2,
        ),
        Vendor(
            id="VND-VERTEX-04",
            org_id=org_id,
            name="Vertex Logistics Corp",
            vendor_code="VTX-004",
            approved_domain="vertexlogistics.in",
            approved_email="dispatch@vertexlogistics.in",
            address="Plot 19 Industrial Estate, Peenya, Bengaluru 560058",
            tax_id="29AABCV5544N1Z8",
            bank_name="Kotak Mahindra Bank",
            bank_account_masked="****6610",
            bank_account_fingerprint=_fp("KKBK-0008811-6610"),
            ifsc_code="KKBK0008811",
            trusted_contact_name="Deepak Rao",
            trusted_contact_role="Logistics Controller",
            trusted_contact_phone="+91-97400-88112",
            trusted_contact_email="deepak.rao@vertexlogistics.in",
            risk_tier="MEDIUM",
            total_spend_ytd=Decimal("980000.00"),
            recurring_exception_count=1,
        ),
        Vendor(
            id="VND-ORION-05",
            org_id=org_id,
            name="Orion Freight Services",
            vendor_code="ORN-005",
            approved_domain="orionfreight.in",
            approved_email="accounts@orionfreight.in",
            # Shares address AND bank fingerprint with Vertex Logistics Corp for GraphRAG anomaly detection!
            address="Plot 19 Industrial Estate, Peenya, Bengaluru 560058",
            tax_id="29AABCO3312P1Z1",
            bank_name="Kotak Mahindra Bank",
            bank_account_masked="****6610",
            bank_account_fingerprint=_fp("KKBK-0008811-6610"),
            ifsc_code="KKBK0008811",
            trusted_contact_name="Meera Krishnan",
            trusted_contact_role="Accounts Head",
            trusted_contact_phone="+91-97411-90021",
            trusted_contact_email="meera@orionfreight.in",
            risk_tier="LOW",
            total_spend_ytd=Decimal("420000.00"),
            recurring_exception_count=0,
        ),
    ]
    db.add_all(vendors)
    db.flush()

    # Vendor historical bank change records
    db.add(
        VendorChangeHistory(
            id="VCH-001",
            vendor_id="VND-NEXUS-02",
            org_id=org_id,
            change_type="BANK_ACCOUNT",
            old_value_masked="HDFC Bank ****4821 (HDFC0001234)",
            new_value_masked="ICICI Bank ****9904 (ICIC0007788)",
            requested_via="EMAIL_CORRESPONDENCE",
            sender_domain="vendor-billing.co",
            authorized=False,
            authorization_status="BLOCKED_UNVERIFIED",
            notes="Incoming email from lookalike domain vendor-billing.co; no prior change ticket exists.",
        )
    )

    # Generate real PDF & scanned PNG documents
    scen_a = generate_scenario_a_docs()
    scen_b = generate_scenario_b_docs()
    scen_c = generate_scenario_c_docs()
    add_docs = generate_additional_docs()

    docs = [
        DocumentRecord(
            id="DOC-PO-1001",
            org_id=org_id,
            vendor_id="VND-APEX-01",
            doc_type="PO",
            title="PO-2026-1001 - Enterprise ProBook 14 Laptops (100 units)",
            file_path=str(scen_a["po"]),
            mime_type="application/pdf",
            page_count=1,
            raw_text="PURCHASE ORDER PO-2026-1001 Vendor: Apex Electronics Pvt Ltd SKU LAP-PRO14 Qty 100 INR 45,000.00 Total INR 45,00,000.00",
        ),
        DocumentRecord(
            id="DOC-INV-1001",
            org_id=org_id,
            vendor_id="VND-APEX-01",
            doc_type="INVOICE",
            title="INV-2026-1001 - Apex Electronics (100 Laptops)",
            file_path=str(scen_a["invoice"]),
            mime_type="application/pdf",
            page_count=1,
            raw_text="TAX INVOICE INV-2026-1001 Purchase Order PO-2026-1001 LAP-PRO14 Qty 100 Unit Price INR 45,000.00 Total Amount INR 45,00,000.00",
        ),
        DocumentRecord(
            id="DOC-GRN-1001",
            org_id=org_id,
            vendor_id="VND-APEX-01",
            doc_type="GRN",
            title="GRN-2026-1001 - Scanned Warehouse Receipt (Handwritten)",
            file_path=str(scen_a["grn"]),
            mime_type="image/png",
            page_count=1,
            raw_text="GOODS RECEIPT NOTE GRN-2026-1001 PO Reference PO-2026-1001 12 boxes damaged, 88 accepted. Accepted Qty: 88 | Damaged Qty: 12",
        ),
        DocumentRecord(
            id="DOC-CNT-APEX",
            org_id=org_id,
            vendor_id="VND-APEX-01",
            doc_type="CONTRACT",
            title="MSA-APEX-2026 - Master Hardware Supply Agreement",
            file_path=str(scen_a["contract"]),
            mime_type="application/pdf",
            page_count=1,
            raw_text="MSA-APEX-2026 Clause 3.1 LAP-PRO14 INR 45,000.00. Clause 6.4 Damaged or rejected units noted on GRN withheld from settlement.",
        ),
        DocumentRecord(
            id="DOC-INV-2002",
            org_id=org_id,
            vendor_id="VND-NEXUS-02",
            doc_type="INVOICE",
            title="INV-2026-2002 - Nexus Cloud (BEC Bank Change)",
            file_path=str(scen_b["invoice"]),
            mime_type="application/pdf",
            page_count=1,
            raw_text="INV-2026-2002 Sender accounts@vendor-billing.co UPDATED BANK ACCOUNT ICICI Bank ****9904 IFSC ICIC0007788 Total INR 18,50,000.00",
        ),
        DocumentRecord(
            id="DOC-CORR-2002",
            org_id=org_id,
            vendor_id="VND-NEXUS-02",
            doc_type="CORRESPONDENCE",
            title="CORR-BEC-2002 - Suspicious Bank Update Email",
            file_path=str(scen_b["correspondence"]),
            mime_type="application/pdf",
            page_count=1,
            raw_text="From accounts@vendor-billing.co URGENT Updated Beneficiary Bank Account ICICI Bank ****9904 IFSC ICIC0007788 call +91-90000-11223",
        ),
        DocumentRecord(
            id="DOC-CNT-ABC",
            org_id=org_id,
            vendor_id="VND-ABC-03",
            doc_type="CONTRACT",
            title="CNT-ABC-2026 - Master Supply Contract (INR 1,000/unit)",
            file_path=str(scen_c["contract"]),
            mime_type="application/pdf",
            page_count=1,
            raw_text="CNT-ABC-2026 Clause 4.2 Cloud Edge Gateway Module SKU CEG-400 Contracted Unit Price INR 1,000.00 per unit 2% Early Pay <= 10d",
        ),
        DocumentRecord(
            id="DOC-PO-3003",
            org_id=org_id,
            vendor_id="VND-ABC-03",
            doc_type="PO",
            title="PO-2026-3003 - 250 Cloud Edge Gateway Modules",
            file_path=str(scen_c["po"]),
            mime_type="application/pdf",
            page_count=1,
            raw_text="PO-2026-3003 SKU CEG-400 Qty 250 Unit Price INR 1,000.00 Total PO Value INR 2,50,000.00",
        ),
        DocumentRecord(
            id="DOC-INV-3003",
            org_id=org_id,
            vendor_id="VND-ABC-03",
            doc_type="INVOICE",
            title="INV-2026-3003 - ABC Technologies (INR 1,200/unit Overcharge)",
            file_path=str(scen_c["invoice"]),
            mime_type="application/pdf",
            page_count=1,
            raw_text="INV-2026-3003 PO-2026-3003 Contract CNT-ABC-2026 CEG-400 Qty 250 Unit Price INR 1,200.00 Total Amount INR 3,00,000.00",
        ),
        DocumentRecord(
            id="DOC-INV-4001",
            org_id=org_id,
            vendor_id="VND-VERTEX-04",
            doc_type="INVOICE",
            title="INV-2026-4001 - Vertex Logistics Batch A",
            file_path=str(add_docs["INV-2026-4001"]),
            mime_type="application/pdf",
            page_count=1,
            raw_text="INV-2026-4001 PO-2026-4001 Warehouse Freight Batch A Total INR 95,000.00",
        ),
        DocumentRecord(
            id="DOC-INV-4002",
            org_id=org_id,
            vendor_id="VND-VERTEX-04",
            doc_type="INVOICE",
            title="INV-2026-4002 - Vertex Logistics Batch B",
            file_path=str(add_docs["INV-2026-4002"]),
            mime_type="application/pdf",
            page_count=1,
            raw_text="INV-2026-4002 PO-2026-4001 Warehouse Freight Batch B Total INR 94,500.00",
        ),
        DocumentRecord(
            id="DOC-INV-4003",
            org_id=org_id,
            vendor_id="VND-VERTEX-04",
            doc_type="INVOICE",
            title="INV-2026-4003 - Vertex Logistics Batch C",
            file_path=str(add_docs["INV-2026-4003"]),
            mime_type="application/pdf",
            page_count=1,
            raw_text="INV-2026-4003 PO-2026-4001 Warehouse Freight Batch C Total INR 92,000.00",
        ),
        DocumentRecord(
            id="DOC-INV-5001",
            org_id=org_id,
            vendor_id="VND-APEX-01",
            doc_type="INVOICE",
            title="INV-2026-5001 - USB-C Enterprise Docks (Clean Match)",
            file_path=str(add_docs["INV-2026-5001"]),
            mime_type="application/pdf",
            page_count=1,
            raw_text="INV-2026-5001 PO-2026-5001 USB-C Enterprise Dock Qty 40 Unit Price INR 4,000.00 Total INR 1,60,000.00",
        ),
    ]
    db.add_all(docs)
    db.flush()

    # Contracts
    contracts = [
        Contract(
            id="CNT-APEX-2026",
            org_id=org_id,
            vendor_id="VND-APEX-01",
            contract_number="MSA-APEX-2026",
            title="Master Hardware Supply Agreement - Apex Electronics",
            effective_date=dt.date(2026, 1, 1),
            expiry_date=dt.date(2026, 12, 31),
            currency="INR",
            payment_terms="Net 30",
            early_payment_discount_pct=Decimal("1.50"),
            early_payment_days=10,
            acceptance_policy="Damaged or rejected units noted on signed GRN must be deducted prior to settlement; partial payment authorized for accepted units only.",
            pricing_clauses_json=[
                {"clause": "3.1", "sku": "LAP-PRO14", "description": "Enterprise ProBook 14 Laptop", "unit_price": "45000.00"},
                {"clause": "3.2", "sku": "DOCK-USBC", "description": "USB-C Enterprise Dock", "unit_price": "4000.00"},
            ],
            document_id="DOC-CNT-APEX",
            status="ACTIVE",
        ),
        Contract(
            id="CNT-NEXUS-2026",
            org_id=org_id,
            vendor_id="VND-NEXUS-02",
            contract_number="MSA-NEXUS-2026",
            title="Cloud Infrastructure Annual Maintenance Agreement",
            effective_date=dt.date(2026, 1, 1),
            expiry_date=dt.date(2026, 12, 31),
            currency="INR",
            payment_terms="Net 15",
            early_payment_discount_pct=Decimal("0.00"),
            early_payment_days=0,
            acceptance_policy="All remittance account modifications require dual-channel out-of-band verification with registered VP Finance.",
            pricing_clauses_json=[
                {"clause": "2.1", "sku": "CLD-RACK-MNT", "description": "Enterprise Cloud GPU Rack Maintenance", "unit_price": "1850000.00"},
            ],
            status="ACTIVE",
        ),
        Contract(
            id="CNT-ABC-2026",
            org_id=org_id,
            vendor_id="VND-ABC-03",
            contract_number="CNT-ABC-2026",
            title="Master Supply Contract - ABC Technologies Ltd",
            effective_date=dt.date(2026, 1, 1),
            expiry_date=dt.date(2026, 12, 31),
            currency="INR",
            payment_terms="Net 30",
            early_payment_discount_pct=Decimal("2.00"),
            early_payment_days=10,
            acceptance_policy="Fixed firm rate INR 1,000.00/unit for CEG-400. No surcharges without signed CFO addendum.",
            pricing_clauses_json=[
                {"clause": "4.2", "sku": "CEG-400", "description": "Cloud Edge Gateway Module", "unit_price": "1000.00"},
            ],
            document_id="DOC-CNT-ABC",
            status="ACTIVE",
        ),
        Contract(
            id="CNT-VERTEX-2026",
            org_id=org_id,
            vendor_id="VND-VERTEX-04",
            contract_number="MSA-VTX-2026",
            title="Regional Warehouse Freight Services Agreement",
            effective_date=dt.date(2026, 1, 1),
            expiry_date=dt.date(2026, 12, 31),
            currency="INR",
            payment_terms="Net 30",
            early_payment_discount_pct=Decimal("1.00"),
            early_payment_days=10,
            acceptance_policy="Single project freight dispatches exceeding INR 100,000 require consolidated PO billing.",
            pricing_clauses_json=[
                {"clause": "5.1", "sku": "FRT-BATCH", "description": "Warehouse Freight Batch", "unit_price": "95000.00"},
            ],
            status="ACTIVE",
        ),
    ]
    db.add_all(contracts)
    db.flush()

    # Purchase Orders
    pos = [
        PurchaseOrder(
            id="PO-2026-1001",
            org_id=org_id,
            vendor_id="VND-APEX-01",
            contract_id="CNT-APEX-2026",
            po_number="PO-2026-1001",
            project_code="PRJ-IT-2026",
            department="Enterprise IT",
            currency="INR",
            total_amount=Decimal("4500000.00"),
            order_date=dt.date(2026, 12, 1),
            status="ISSUED",
            document_id="DOC-PO-1001",
        ),
        PurchaseOrder(
            id="PO-2026-2002",
            org_id=org_id,
            vendor_id="VND-NEXUS-02",
            contract_id="CNT-NEXUS-2026",
            po_number="PO-2026-2002",
            project_code="PRJ-CLOUD-02",
            department="Cloud Operations",
            currency="INR",
            total_amount=Decimal("1850000.00"),
            order_date=dt.date(2026, 12, 5),
            status="ISSUED",
        ),
        PurchaseOrder(
            id="PO-2026-3003",
            org_id=org_id,
            vendor_id="VND-ABC-03",
            contract_id="CNT-ABC-2026",
            po_number="PO-2026-3003",
            project_code="PRJ-EDGE-03",
            department="Network Engineering",
            currency="INR",
            total_amount=Decimal("250000.00"),
            order_date=dt.date(2026, 12, 6),
            status="ISSUED",
            document_id="DOC-PO-3003",
        ),
        PurchaseOrder(
            id="PO-2026-4001",
            org_id=org_id,
            vendor_id="VND-VERTEX-04",
            contract_id="CNT-VERTEX-2026",
            po_number="PO-2026-4001",
            project_code="PRJ-WH-09",
            department="Supply Chain",
            currency="INR",
            total_amount=Decimal("281500.00"),
            order_date=dt.date(2026, 12, 9),
            status="ISSUED",
        ),
        PurchaseOrder(
            id="PO-2026-5001",
            org_id=org_id,
            vendor_id="VND-APEX-01",
            contract_id="CNT-APEX-2026",
            po_number="PO-2026-5001",
            project_code="PRJ-IT-2026",
            department="Enterprise IT",
            currency="INR",
            total_amount=Decimal("160000.00"),
            order_date=dt.date(2026, 12, 2),
            status="ISSUED",
        ),
    ]
    db.add_all(pos)
    db.flush()

    db.add_all([
        PurchaseOrderItem(id="POI-1001", po_id="PO-2026-1001", sku="LAP-PRO14", description="Enterprise ProBook 14 Laptop", ordered_qty=Decimal("100.00"), unit_price=Decimal("45000.00"), line_total=Decimal("4500000.00")),
        PurchaseOrderItem(id="POI-2002", po_id="PO-2026-2002", sku="CLD-RACK-MNT", description="Enterprise Cloud GPU Rack Maintenance", ordered_qty=Decimal("1.00"), unit_price=Decimal("1850000.00"), line_total=Decimal("1850000.00")),
        PurchaseOrderItem(id="POI-3003", po_id="PO-2026-3003", sku="CEG-400", description="Cloud Edge Gateway Module", ordered_qty=Decimal("250.00"), unit_price=Decimal("1000.00"), line_total=Decimal("250000.00")),
        PurchaseOrderItem(id="POI-4001", po_id="PO-2026-4001", sku="FRT-BATCH", description="Warehouse Freight Batch", ordered_qty=Decimal("3.00"), unit_price=Decimal("93833.33"), line_total=Decimal("281500.00")),
        PurchaseOrderItem(id="POI-5001", po_id="PO-2026-5001", sku="DOCK-USBC", description="USB-C Enterprise Dock", ordered_qty=Decimal("40.00"), unit_price=Decimal("4000.00"), line_total=Decimal("160000.00")),
    ])

    # Goods Receipts
    grns = [
        GoodsReceipt(
            id="GRN-2026-1001",
            org_id=org_id,
            po_id="PO-2026-1001",
            vendor_id="VND-APEX-01",
            grn_number="GRN-2026-1001",
            delivery_date=dt.date(2026, 12, 9),
            receiver_name="Suresh Nair",
            receiver_remarks="12 boxes damaged, 88 accepted. Water & corner crush damage on 12 cartons - hold payment.",
            signature_present=True,
            document_id="DOC-GRN-1001",
        ),
        GoodsReceipt(
            id="GRN-2026-3003",
            org_id=org_id,
            po_id="PO-2026-3003",
            vendor_id="VND-ABC-03",
            grn_number="GRN-2026-3003",
            delivery_date=dt.date(2026, 12, 12),
            receiver_name="Rohan Verma",
            receiver_remarks="All 250 CEG-400 units inspected and accepted in good condition.",
            signature_present=True,
        ),
        GoodsReceipt(
            id="GRN-2026-5001",
            org_id=org_id,
            po_id="PO-2026-5001",
            vendor_id="VND-APEX-01",
            grn_number="GRN-2026-5001",
            delivery_date=dt.date(2026, 12, 7),
            receiver_name="Suresh Nair",
            receiver_remarks="40 USB-C docks received intact.",
            signature_present=True,
        ),
    ]
    db.add_all(grns)
    db.flush()

    db.add_all([
        GoodsReceiptItem(id="GRNI-1001", grn_id="GRN-2026-1001", sku="LAP-PRO14", description="Enterprise ProBook 14 Laptop", received_qty=Decimal("100.00"), accepted_qty=Decimal("88.00"), rejected_qty=Decimal("12.00"), damaged_qty=Decimal("12.00")),
        GoodsReceiptItem(id="GRNI-3003", grn_id="GRN-2026-3003", sku="CEG-400", description="Cloud Edge Gateway Module", received_qty=Decimal("250.00"), accepted_qty=Decimal("250.00"), rejected_qty=Decimal("0.00"), damaged_qty=Decimal("0.00")),
        GoodsReceiptItem(id="GRNI-5001", grn_id="GRN-2026-5001", sku="DOCK-USBC", description="USB-C Enterprise Dock", received_qty=Decimal("40.00"), accepted_qty=Decimal("40.00"), rejected_qty=Decimal("0.00"), damaged_qty=Decimal("0.00")),
    ])

    # Invoices (Scenario A, B, C, Splitting, Duplicate, Clean Paid)
    invoices = [
        Invoice(
            id="INV-2026-1001",
            org_id=org_id,
            vendor_id="VND-APEX-01",
            po_id="PO-2026-1001",
            contract_id="CNT-APEX-2026",
            grn_id="GRN-2026-1001",
            document_id="DOC-INV-1001",
            invoice_number="INV-2026-1001",
            invoice_date=dt.date(2026, 12, 10),
            due_date=dt.date(2027, 1, 9),
            currency="INR",
            payment_terms="Net 30",
            subtotal_amount=Decimal("4500000.00"),
            tax_amount=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            shipping_amount=Decimal("0.00"),
            total_amount=Decimal("4500000.00"),
            submitted_bank_account_masked="****3319",
            submitted_ifsc="SBIN0004412",
            submitted_sender_email="ar@apexelectronics.in",
            status="RECEIVED",
            payment_status="NOT_SCHEDULED",
            scenario_tag="SCENARIO_A",
        ),
        Invoice(
            id="INV-2026-2002",
            org_id=org_id,
            vendor_id="VND-NEXUS-02",
            po_id="PO-2026-2002",
            contract_id="CNT-NEXUS-2026",
            document_id="DOC-INV-2002",
            invoice_number="INV-2026-2002",
            invoice_date=dt.date(2026, 12, 12),
            due_date=dt.date(2026, 12, 27),
            currency="INR",
            payment_terms="Net 15",
            subtotal_amount=Decimal("1850000.00"),
            tax_amount=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            shipping_amount=Decimal("0.00"),
            total_amount=Decimal("1850000.00"),
            submitted_bank_account_masked="****9904",
            submitted_ifsc="ICIC0007788",
            submitted_sender_email="accounts@vendor-billing.co",
            status="RECEIVED",
            payment_status="NOT_SCHEDULED",
            scenario_tag="SCENARIO_B",
        ),
        Invoice(
            id="INV-2026-3003",
            org_id=org_id,
            vendor_id="VND-ABC-03",
            po_id="PO-2026-3003",
            contract_id="CNT-ABC-2026",
            grn_id="GRN-2026-3003",
            document_id="DOC-INV-3003",
            invoice_number="INV-2026-3003",
            invoice_date=dt.date(2026, 12, 14),
            due_date=dt.date(2027, 1, 13),
            currency="INR",
            payment_terms="Net 30",
            subtotal_amount=Decimal("300000.00"),
            tax_amount=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            shipping_amount=Decimal("0.00"),
            total_amount=Decimal("300000.00"),
            submitted_bank_account_masked="****7102",
            submitted_ifsc="UTIB0000511",
            submitted_sender_email="billing@abctech.co.in",
            status="RECEIVED",
            payment_status="NOT_SCHEDULED",
            scenario_tag="SCENARIO_C",
        ),
        Invoice(
            id="INV-2026-4001",
            org_id=org_id,
            vendor_id="VND-VERTEX-04",
            po_id="PO-2026-4001",
            contract_id="CNT-VERTEX-2026",
            document_id="DOC-INV-4001",
            invoice_number="INV-2026-4001",
            invoice_date=dt.date(2026, 12, 11),
            due_date=dt.date(2027, 1, 10),
            currency="INR",
            payment_terms="Net 30",
            subtotal_amount=Decimal("95000.00"),
            total_amount=Decimal("95000.00"),
            submitted_bank_account_masked="****6610",
            submitted_ifsc="KKBK0008811",
            submitted_sender_email="dispatch@vertexlogistics.in",
            status="RECEIVED",
            payment_status="NOT_SCHEDULED",
            scenario_tag="SPLIT_INVOICE",
        ),
        Invoice(
            id="INV-2026-4002",
            org_id=org_id,
            vendor_id="VND-VERTEX-04",
            po_id="PO-2026-4001",
            contract_id="CNT-VERTEX-2026",
            document_id="DOC-INV-4002",
            invoice_number="INV-2026-4002",
            invoice_date=dt.date(2026, 12, 11),
            due_date=dt.date(2027, 1, 10),
            currency="INR",
            payment_terms="Net 30",
            subtotal_amount=Decimal("94500.00"),
            total_amount=Decimal("94500.00"),
            submitted_bank_account_masked="****6610",
            submitted_ifsc="KKBK0008811",
            submitted_sender_email="dispatch@vertexlogistics.in",
            status="RECEIVED",
            payment_status="NOT_SCHEDULED",
            scenario_tag="SPLIT_INVOICE",
        ),
        Invoice(
            id="INV-2026-4003",
            org_id=org_id,
            vendor_id="VND-VERTEX-04",
            po_id="PO-2026-4001",
            contract_id="CNT-VERTEX-2026",
            document_id="DOC-INV-4003",
            invoice_number="INV-2026-4003",
            invoice_date=dt.date(2026, 12, 12),
            due_date=dt.date(2027, 1, 11),
            currency="INR",
            payment_terms="Net 30",
            subtotal_amount=Decimal("92000.00"),
            total_amount=Decimal("92000.00"),
            submitted_bank_account_masked="****6610",
            submitted_ifsc="KKBK0008811",
            submitted_sender_email="dispatch@vertexlogistics.in",
            status="RECEIVED",
            payment_status="NOT_SCHEDULED",
            scenario_tag="SPLIT_INVOICE",
        ),
        Invoice(
            id="INV-2026-5001",
            org_id=org_id,
            vendor_id="VND-APEX-01",
            po_id="PO-2026-5001",
            contract_id="CNT-APEX-2026",
            grn_id="GRN-2026-5001",
            document_id="DOC-INV-5001",
            invoice_number="INV-2026-5001",
            invoice_date=dt.date(2026, 12, 15),
            due_date=dt.date(2027, 1, 14),
            currency="INR",
            payment_terms="Net 30",
            subtotal_amount=Decimal("160000.00"),
            total_amount=Decimal("160000.00"),
            submitted_bank_account_masked="****3319",
            submitted_ifsc="SBIN0004412",
            submitted_sender_email="ar@apexelectronics.in",
            status="APPROVED",
            payment_status="SCHEDULED",
            payment_reference="UTR-2026-99812",
            scheduled_payment_date=dt.date(2026, 12, 24),
            scenario_tag="CLEAN_EARLY_DISCOUNT",
        ),
    ]
    db.add_all(invoices)
    db.flush()

    db.add_all([
        InvoiceLineItem(id="ILI-1001", invoice_id="INV-2026-1001", sku="LAP-PRO14", description="Enterprise ProBook 14 Laptop", quantity=Decimal("100.00"), unit_price=Decimal("45000.00"), line_total=Decimal("4500000.00")),
        InvoiceLineItem(id="ILI-2002", invoice_id="INV-2026-2002", sku="CLD-RACK-MNT", description="Enterprise Cloud GPU Rack Maintenance", quantity=Decimal("1.00"), unit_price=Decimal("1850000.00"), line_total=Decimal("1850000.00")),
        InvoiceLineItem(id="ILI-3003", invoice_id="INV-2026-3003", sku="CEG-400", description="Cloud Edge Gateway Module", quantity=Decimal("250.00"), unit_price=Decimal("1200.00"), line_total=Decimal("300000.00")),
        InvoiceLineItem(id="ILI-4001", invoice_id="INV-2026-4001", sku="FRT-BATCH", description="Warehouse Freight Batch A", quantity=Decimal("1.00"), unit_price=Decimal("95000.00"), line_total=Decimal("95000.00")),
        InvoiceLineItem(id="ILI-4002", invoice_id="INV-2026-4002", sku="FRT-BATCH", description="Warehouse Freight Batch B", quantity=Decimal("1.00"), unit_price=Decimal("94500.00"), line_total=Decimal("94500.00")),
        InvoiceLineItem(id="ILI-4003", invoice_id="INV-2026-4003", sku="FRT-BATCH", description="Warehouse Freight Batch C", quantity=Decimal("1.00"), unit_price=Decimal("92000.00"), line_total=Decimal("92000.00")),
        InvoiceLineItem(id="ILI-5001", invoice_id="INV-2026-5001", sku="DOCK-USBC", description="USB-C Enterprise Dock", quantity=Decimal("40.00"), unit_price=Decimal("4000.00"), line_total=Decimal("160000.00")),
    ])

    # Pre-seed BEC suspicious inbound email for Scenario B
    db.add(
        EmailMessage(
            id="EML-BEC-2002",
            org_id=org_id,
            vendor_id="VND-NEXUS-02",
            invoice_id="INV-2026-2002",
            direction="INBOUND_SUSPICIOUS",
            sender_email="accounts@vendor-billing.co",
            sender_domain="vendor-billing.co",
            recipient_email="ap@acme-enterprise.com",
            subject="URGENT: Updated Beneficiary Bank Account for INV-2026-2002",
            body=(
                "Dear Accounts Payable Team,\n"
                "Please remit INR 18,50,000.00 immediately to our new treasury bank account:\n"
                "Bank: ICICI Bank | Account Number: 009901559904 (****9904) | IFSC: ICIC0007788\n"
                "For confirmation call our new desk at +91-90000-11223 today."
            ),
            bec_flags_json=["LOOKALIKE_DOMAIN", "UNVERIFIED_BANK_CHANGE", "UNTRUSTED_CALLBACK_NUMBER", "URGENCY_PRESSURE"],
            approval_status="INGESTED",
        )
    )

    # Seed verified prior Hindsight memories so Memory Recall & Memory vs No-Memory Comparison are immediately meaningful!
    seeded_memories = [
        HindsightLocalMemory(
            id="MEM-HIST-ABC-01",
            org_id=org_id,
            vendor_id="VND-ABC-03",
            bank_id=f"{org_id}-vendor-VND-ABC-03",
            operation="RETAIN",
            memory_type="VERIFIED_RESOLUTION",
            content=(
                "Prior Incident INV-2025-8812 (Vendor VND-ABC-03 / ABC Technologies Ltd): "
                "Submitted invoice at unit price INR 1,150.00/unit for SKU CEG-400 instead of contracted INR 1,000.00/unit "
                "under CNT-ABC-2026 Clause 4.2. AP Manager Priya Sharma rejected surcharge and confirmed unit price INR 1,000.00. "
                "Vendor issued credit note CN-2025-441 within 24 hours of clarification email."
            ),
            source_invoice_id="INV-2025-8812",
            source_contract_ref="CNT-ABC-2026",
            verified=True,
            metadata_json={
                "vendor_id": "VND-ABC-03",
                "invoice_id": "INV-2025-8812",
                "contract_ref": "CNT-ABC-2026",
                "original_unit_price": "1150.00",
                "verified_unit_price": "1000.00",
                "exception_category": "CONTRACT_PRICE_MISMATCH",
                "reviewer_decision": "APPROVED_CONTRACT_RATE_CORRECTION",
                "resolution_date": "2025-11-18",
            },
        ),
        HindsightLocalMemory(
            id="MEM-HIST-APEX-01",
            org_id=org_id,
            vendor_id="VND-APEX-01",
            bank_id=f"{org_id}-vendor-VND-APEX-01",
            operation="RETAIN",
            memory_type="VERIFIED_RESOLUTION",
            content=(
                "Prior Incident INV-2026-0412 (Vendor VND-APEX-01 / Apex Electronics Pvt Ltd): "
                "Transit damage observed on 4 laptop cartons in GRN-2026-0412; partial payment released strictly for "
                "accepted quantity per MSA-APEX-2026 Clause 6.4 while holding disputed damaged value pending vendor credit note."
            ),
            source_invoice_id="INV-2026-0412",
            source_contract_ref="MSA-APEX-2026",
            verified=True,
            metadata_json={
                "vendor_id": "VND-APEX-01",
                "invoice_id": "INV-2026-0412",
                "contract_ref": "MSA-APEX-2026",
                "exception_category": "DAMAGED_GOODS",
                "reviewer_decision": "PARTIAL_PAYMENT_APPROVED",
                "resolution_date": "2026-09-22",
            },
        ),
        HindsightLocalMemory(
            id="MEM-HIST-POL-01",
            org_id=org_id,
            vendor_id=None,
            bank_id=f"{org_id}-policy",
            operation="RETAIN",
            memory_type="POLICY_OBSERVATION",
            content=(
                "Legacy FY2025 observation (POL-V1): Price variances up to 2.00% were previously auto-cleared without manager escalation. "
                "Note: Superseded by POL-V2 (0.50% tolerance, mandatory escalation above INR 50,000)."
            ),
            source_invoice_id=None,
            source_contract_ref="POL-V1",
            verified=True,
            metadata_json={"policy_version": 1, "price_variance_tolerance_pct": "2.00"},
        ),
    ]
    db.add_all(seeded_memories)

    db.add(
        AuditEvent(
            id="AUD-SEED-001",
            org_id=org_id,
            entity_type="SYSTEM",
            entity_id=org_id,
            action="ENTERPRISE_SEED_INITIALIZED",
            actor="SYSTEM",
            actor_role="SYSTEM",
            details_json={"scenarios": ["SCENARIO_A", "SCENARIO_B", "SCENARIO_C", "SPLIT_INVOICE"], "active_policy": "POL-V2"},
        )
    )

    db.commit()
    return {"seeded": True, "vendors": len(vendors), "invoices": len(invoices), "documents": len(docs)}
