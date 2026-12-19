from pathlib import Path
from typing import Dict, Tuple
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from backend.config import SYNTHETIC_DOCS_DIR


def _get_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/calibrib.ttf"]
        if bold
        else ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/calibri.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _get_handwriting_font(size: int) -> ImageFont.ImageFont:
    for path in [
        "C:/Windows/Fonts/segoeprb.ttf",
        "C:/Windows/Fonts/segoepr.ttf",
        "C:/Windows/Fonts/inkfree.ttf",
        "C:/Windows/Fonts/comicbd.ttf",
        "C:/Windows/Fonts/comic.ttf",
    ]:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return _get_font(size, bold=True)


def _draw_pdf_header(c: canvas.Canvas, title: str, subtitle: str, badge: str) -> None:
    w, h = A4
    c.setFillColor(colors.HexColor("#0F172A"))
    c.rect(0, h - 90, w, 90, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(42, h - 42, title)
    c.setFont("Helvetica", 10)
    c.setFillColor(colors.HexColor("#94A3B8"))
    c.drawString(42, h - 62, subtitle)
    c.setFillColor(colors.HexColor("#1E293B"))
    c.roundRect(w - 175, h - 62, 135, 28, 6, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#38BDF8"))
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(w - 107, h - 52, badge)


def generate_scenario_a_docs() -> Dict[str, Path]:
    """Generate PO PDF, Invoice PDF, Contract PDF, and Scanned Handwritten GRN PNG for Scenario A."""
    SYNTHETIC_DOCS_DIR.mkdir(parents=True, exist_ok=True)
    paths: Dict[str, Path] = {}

    # 1. Purchase Order PDF
    po_path = SYNTHETIC_DOCS_DIR / "PO-2026-1001.pdf"
    c = canvas.Canvas(str(po_path), pagesize=A4)
    w, h = A4
    _draw_pdf_header(c, "PURCHASE ORDER", "Acme Enterprise Operations Pvt Ltd | GSTIN: 29AABCA1234F1Z5", "PO-2026-1001")
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 11)
    c.drawString(42, h - 125, "Vendor: Apex Electronics Pvt Ltd (VND-APEX-01)")
    c.setFont("Helvetica", 10)
    c.drawString(42, h - 142, "PO Number: PO-2026-1001    |    Order Date: 2026-12-01    |    Project: PRJ-IT-2026")
    c.drawString(42, h - 158, "Department: Enterprise IT Infrastructure    |    Payment Terms: Net 30    |    Currency: INR")
    c.line(42, h - 175, w - 42, h - 175)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(42, h - 198, "SKU")
    c.drawString(125, h - 198, "Description")
    c.drawString(345, h - 198, "Ordered Qty")
    c.drawString(425, h - 198, "Unit Price")
    c.drawString(500, h - 198, "Line Total")
    c.setFont("Helvetica", 10)
    c.drawString(42, h - 222, "LAP-PRO14")
    c.drawString(125, h - 222, "Enterprise ProBook 14 Laptop")
    c.drawString(345, h - 222, "100")
    c.drawString(425, h - 222, "INR 45,000.00")
    c.drawString(500, h - 222, "INR 45,00,000.00")
    c.line(42, h - 242, w - 42, h - 242)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(355, h - 270, "Total PO Value: INR 45,00,000.00")
    c.save()
    paths["po"] = po_path

    # 2. Invoice PDF (100 laptops billed)
    inv_path = SYNTHETIC_DOCS_DIR / "INV-2026-1001.pdf"
    c = canvas.Canvas(str(inv_path), pagesize=A4)
    _draw_pdf_header(c, "TAX INVOICE", "Apex Electronics Pvt Ltd | 42 Tech Park, Bengaluru 560001", "INV-2026-1001")
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 11)
    c.drawString(42, h - 125, "Bill To: Acme Enterprise Operations Pvt Ltd")
    c.setFont("Helvetica", 10)
    c.drawString(42, h - 144, "Invoice Number: INV-2026-1001")
    c.drawString(260, h - 144, "Invoice Date: 2026-12-10")
    c.drawString(430, h - 144, "Due Date: 2027-01-09")
    c.drawString(42, h - 162, "Purchase Order: PO-2026-1001")
    c.drawString(260, h - 162, "Payment Terms: Net 30")
    c.drawString(430, h - 162, "Currency: INR")
    c.drawString(42, h - 180, "Bank Reference: State Bank of India | A/C ****3319 | IFSC: SBIN0004412")
    c.line(42, h - 196, w - 42, h - 196)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(42, h - 216, "Item Code")
    c.drawString(120, h - 216, "Item Description")
    c.drawString(335, h - 216, "Qty")
    c.drawString(395, h - 216, "Unit Price")
    c.drawString(490, h - 216, "Amount")
    c.setFont("Helvetica", 10)
    c.drawString(42, h - 242, "LAP-PRO14")
    c.drawString(120, h - 242, "Enterprise ProBook 14 Laptop")
    c.drawString(335, h - 242, "100")
    c.drawString(395, h - 242, "INR 45,000.00")
    c.drawString(490, h - 242, "INR 45,00,000.00")
    c.line(42, h - 266, w - 42, h - 266)
    c.drawString(360, h - 290, "Subtotal:")
    c.drawString(490, h - 290, "INR 45,00,000.00")
    c.drawString(360, h - 308, "Tax (0% Exempt SEZ):")
    c.drawString(490, h - 308, "INR 0.00")
    c.drawString(360, h - 326, "Shipping Charges:")
    c.drawString(490, h - 326, "INR 0.00")
    c.setFont("Helvetica-Bold", 12)
    c.drawString(360, h - 352, "Total Amount:")
    c.drawString(490, h - 352, "INR 45,00,000.00")
    c.save()
    paths["invoice"] = inv_path

    # 3. Contract PDF
    contract_path = SYNTHETIC_DOCS_DIR / "CONTRACT-APEX-2026.pdf"
    c = canvas.Canvas(str(contract_path), pagesize=A4)
    _draw_pdf_header(c, "MASTER HARDWARE SUPPLY AGREEMENT", "Contract Ref: MSA-APEX-2026 | Effective 2026-01-01 to 2026-12-31", "MSA-APEX-2026")
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 11)
    c.drawString(42, h - 130, "Clause 3.1 - Hardware Unit Pricing")
    c.setFont("Helvetica", 10)
    c.drawString(42, h - 148, "Enterprise ProBook 14 Laptop (SKU: LAP-PRO14) contracted rate: INR 45,000.00 per unit.")
    c.setFont("Helvetica-Bold", 11)
    c.drawString(42, h - 182, "Clause 6.4 - Goods Acceptance & Damaged Delivery Policy")
    c.setFont("Helvetica", 10)
    c.drawString(42, h - 200, "Buyer reserves the right to inspect delivered units at the Central Warehouse.")
    c.drawString(42, h - 216, "Damaged or rejected units noted on the signed Goods Receipt Note (GRN) shall be withheld")
    c.drawString(42, h - 232, "from settlement. Only accepted units are eligible for partial payment release pending Credit Note.")
    c.save()
    paths["contract"] = contract_path

    # 4. Scanned GRN PNG with clear handwritten damaged-goods remark
    grn_path = SYNTHETIC_DOCS_DIR / "GRN-2026-1001.png"
    img = Image.new("RGB", (1200, 1550), (247, 245, 239))
    draw = ImageDraw.Draw(img)
    title_f = _get_font(34, bold=True)
    h_f = _get_font(22, bold=True)
    body_f = _get_font(20, bold=False)
    hw_f = _get_handwriting_font(30)

    # Border & header
    draw.rectangle([45, 45, 1155, 1500], outline=(30, 41, 59), width=3)
    draw.rectangle([45, 45, 1155, 165], fill=(20, 30, 48))
    draw.text((80, 78), "GOODS RECEIPT NOTE (GRN) - SCANNED COPY", fill=(255, 255, 255), font=title_f)
    draw.text((850, 92), "GRN-2026-1001", fill=(56, 189, 248), font=h_f)

    # Metadata block
    draw.text((80, 200), "Vendor: Apex Electronics Pvt Ltd", fill=(15, 23, 42), font=h_f)
    draw.text((80, 240), "PO Reference: PO-2026-1001", fill=(15, 23, 42), font=body_f)
    draw.text((540, 240), "Delivery Date: 2026-12-09", fill=(15, 23, 42), font=body_f)
    draw.text((80, 276), "Warehouse: Central Receiving Dock B", fill=(15, 23, 42), font=body_f)
    draw.text((540, 276), "Receiver: Suresh Nair (WH-Lead)", fill=(15, 23, 42), font=body_f)

    # Table
    draw.rectangle([80, 340, 1120, 405], fill=(226, 232, 240), outline=(51, 65, 85), width=2)
    draw.text((100, 360), "SKU", fill=(15, 23, 42), font=h_f)
    draw.text((260, 360), "Item Description", fill=(15, 23, 42), font=h_f)
    draw.text((640, 360), "Invoiced Qty", fill=(15, 23, 42), font=h_f)
    draw.text((820, 360), "Received Qty", fill=(15, 23, 42), font=h_f)
    draw.text((985, 360), "Status", fill=(15, 23, 42), font=h_f)

    draw.rectangle([80, 405, 1120, 505], fill=(255, 255, 255), outline=(51, 65, 85), width=2)
    draw.text((100, 440), "LAP-PRO14", fill=(15, 23, 42), font=body_f)
    draw.text((260, 440), "Enterprise ProBook 14 Laptop", fill=(15, 23, 42), font=body_f)
    draw.text((675, 440), "100", fill=(15, 23, 42), font=body_f)
    # Crossed out 100
    draw.line([(665, 452), (725, 452)], fill=(185, 28, 28), width=4)
    draw.text((855, 440), "100", fill=(15, 23, 42), font=body_f)
    draw.text((985, 440), "PARTIAL", fill=(180, 83, 9), font=h_f)

    # Handwritten inspection remarks box
    draw.rectangle([80, 560, 1120, 830], fill=(255, 252, 240), outline=(100, 116, 139), width=2)
    draw.text((100, 580), "RECEIVER INSPECTION REMARKS (HANDWRITTEN):", fill=(71, 85, 105), font=h_f)
    draw.text((110, 645), "12 boxes damaged, 88 accepted.", fill=(29, 78, 216), font=hw_f)
    draw.text((110, 705), "Accepted Qty: 88 | Damaged Qty: 12 | Rejected Qty: 12", fill=(29, 78, 216), font=hw_f)
    draw.text((110, 765), "Water & corner crush damage on 12 cartons - hold payment.", fill=(185, 28, 28), font=hw_f)

    # Warehouse Stamp
    draw.rectangle([740, 920, 1080, 1045], outline=(22, 101, 52), width=5)
    draw.text((765, 945), "RECEIVED WITH EXCEPTION", fill=(22, 101, 52), font=h_f)
    draw.text((795, 985), "DATE: 2026-12-09", fill=(22, 101, 52), font=body_f)

    # Signature
    draw.text((100, 955), "Receiver Signature:", fill=(51, 65, 85), font=h_f)
    draw.line([(100, 1045), (440, 1045)], fill=(51, 65, 85), width=2)
    draw.text((135, 995), "Suresh Nair", fill=(30, 64, 175), font=hw_f)

    img.save(grn_path)
    paths["grn"] = grn_path
    return paths


def generate_scenario_b_docs() -> Dict[str, Path]:
    """Generate BEC invoice & suspicious correspondence PDF for Scenario B."""
    SYNTHETIC_DOCS_DIR.mkdir(parents=True, exist_ok=True)
    paths: Dict[str, Path] = {}
    w, h = A4

    inv_path = SYNTHETIC_DOCS_DIR / "INV-2026-2002.pdf"
    c = canvas.Canvas(str(inv_path), pagesize=A4)
    _draw_pdf_header(c, "INVOICE - BANK REMITTANCE UPDATE", "Nexus Cloud Components Ltd | Billing Desk", "INV-2026-2002")
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica", 10)
    c.drawString(42, h - 135, "Invoice Number: INV-2026-2002    |    Date: 2026-12-12    |    Due Date: 2026-12-27")
    c.drawString(42, h - 155, "Purchase Order: PO-2026-2002    |    Currency: INR    |    Terms: Net 15")
    c.drawString(42, h - 175, "Sender Correspondence Email: accounts@vendor-billing.co")
    c.setFillColor(colors.HexColor("#B91C1C"))
    c.setFont("Helvetica-Bold", 10)
    c.drawString(42, h - 200, "UPDATED BANK ACCOUNT: ICICI Bank | A/C ****9904 | IFSC: ICIC0007788 (URGENT REMITTANCE)")
    c.setFillColor(colors.HexColor("#0F172A"))
    c.line(42, h - 218, w - 42, h - 218)
    c.drawString(42, h - 242, "Item: Enterprise Cloud GPU Rack Maintenance (Annual)    |    Qty: 1    |    Amount: INR 18,50,000.00")
    c.setFont("Helvetica-Bold", 12)
    c.drawString(360, h - 290, "Total Amount: INR 18,50,000.00")
    c.save()
    paths["invoice"] = inv_path

    corr_path = SYNTHETIC_DOCS_DIR / "CORR-BEC-2002.pdf"
    c = canvas.Canvas(str(corr_path), pagesize=A4)
    _draw_pdf_header(c, "VENDOR EMAIL CORRESPONDENCE", "Captured Inbound Payment Change Request", "EMAIL-BEC-2002")
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 10)
    c.drawString(42, h - 135, "From: Finance Desk <accounts@vendor-billing.co>")
    c.drawString(42, h - 153, "Subject: URGENT: Updated Beneficiary Bank Account for INV-2026-2002")
    c.setFont("Helvetica", 10)
    c.drawString(42, h - 185, "Dear Accounts Payable Team,")
    c.drawString(42, h - 205, "Please remit INR 18,50,000.00 immediately to our new treasury bank account:")
    c.drawString(42, h - 225, "Bank: ICICI Bank | Account Number: 009901559904 (****9904) | IFSC: ICIC0007788")
    c.drawString(42, h - 245, "For confirmation call our new desk at +91-90000-11223 today.")
    c.save()
    paths["correspondence"] = corr_path
    return paths


def generate_scenario_c_docs() -> Dict[str, Path]:
    """Generate Contract PDF, PO PDF, and Overcharged Invoice PDF (₹50,000 discrepancy) for Scenario C."""
    SYNTHETIC_DOCS_DIR.mkdir(parents=True, exist_ok=True)
    paths: Dict[str, Path] = {}
    w, h = A4

    contract_path = SYNTHETIC_DOCS_DIR / "CONTRACT-ABC-2026.pdf"
    c = canvas.Canvas(str(contract_path), pagesize=A4)
    _draw_pdf_header(c, "MASTER SUPPLY CONTRACT", "ABC Technologies Ltd | Contract Ref: CNT-ABC-2026", "CNT-ABC-2026")
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 11)
    c.drawString(42, h - 130, "Effective Period: 2026-01-01 to 2026-12-31 | Payment Terms: Net 30 (2% Early Pay <= 10d)")
    c.drawString(42, h - 160, "Clause 4.2 - Fixed Contracted Unit Pricing Schedule")
    c.setFont("Helvetica", 10)
    c.drawString(42, h - 182, "Product: Cloud Edge Gateway Module (SKU: CEG-400)")
    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(colors.HexColor("#1D4ED8"))
    c.drawString(42, h - 204, "Contracted Unit Price: INR 1,000.00 per unit (Fixed Firm Rate - No Surcharges)")
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica", 10)
    c.drawString(42, h - 232, "Any invoice exceeding INR 1,000.00/unit requires written bilateral addendum signed by CFO.")
    c.save()
    paths["contract"] = contract_path

    po_path = SYNTHETIC_DOCS_DIR / "PO-2026-3003.pdf"
    c = canvas.Canvas(str(po_path), pagesize=A4)
    _draw_pdf_header(c, "PURCHASE ORDER", "Acme Enterprise Operations Pvt Ltd", "PO-2026-3003")
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica", 10)
    c.drawString(42, h - 135, "Vendor: ABC Technologies Ltd (VND-ABC-03) | Contract: CNT-ABC-2026")
    c.drawString(42, h - 155, "SKU: CEG-400 | Cloud Edge Gateway Module | Qty: 250 | Unit Price: INR 1,000.00")
    c.setFont("Helvetica-Bold", 11)
    c.drawString(42, h - 185, "Total PO Value: INR 2,50,000.00")
    c.save()
    paths["po"] = po_path

    inv_path = SYNTHETIC_DOCS_DIR / "INV-2026-3003.pdf"
    c = canvas.Canvas(str(inv_path), pagesize=A4)
    _draw_pdf_header(c, "TAX INVOICE", "ABC Technologies Ltd | Electronic City, Bengaluru", "INV-2026-3003")
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica", 10)
    c.drawString(42, h - 135, "Invoice Number: INV-2026-3003    |    Invoice Date: 2026-12-14    |    Due Date: 2027-01-13")
    c.drawString(42, h - 155, "Purchase Order: PO-2026-3003    |    Contract: CNT-ABC-2026    |    Currency: INR")
    c.line(42, h - 175, w - 42, h - 175)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(42, h - 198, "SKU")
    c.drawString(125, h - 198, "Description")
    c.drawString(330, h - 198, "Qty")
    c.drawString(395, h - 198, "Unit Price")
    c.drawString(490, h - 198, "Line Total")
    c.setFont("Helvetica", 10)
    c.drawString(42, h - 222, "CEG-400")
    c.drawString(125, h - 222, "Cloud Edge Gateway Module")
    c.drawString(330, h - 222, "250")
    c.drawString(395, h - 222, "INR 1,200.00")
    c.drawString(490, h - 222, "INR 3,00,000.00")
    c.line(42, h - 246, w - 42, h - 246)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(355, h - 278, "Total Amount: INR 3,00,000.00")
    c.save()
    paths["invoice"] = inv_path
    return paths


def generate_additional_docs() -> Dict[str, Path]:
    """Generate clean and edge-case PDFs for splitting, duplicates, and benchmark evaluation."""
    SYNTHETIC_DOCS_DIR.mkdir(parents=True, exist_ok=True)
    paths: Dict[str, Path] = {}
    w, h = A4

    specs = [
        ("INV-2026-4001.pdf", "Vertex Logistics Corp", "PO-2026-4001", "Warehouse Freight Batch A", "1", "95,000.00", "95,000.00", "2026-12-11"),
        ("INV-2026-4002.pdf", "Vertex Logistics Corp", "PO-2026-4001", "Warehouse Freight Batch B", "1", "94,500.00", "94,500.00", "2026-12-11"),
        ("INV-2026-4003.pdf", "Vertex Logistics Corp", "PO-2026-4001", "Warehouse Freight Batch C", "1", "92,000.00", "92,000.00", "2026-12-12"),
        ("INV-2026-5001.pdf", "Apex Electronics Pvt Ltd", "PO-2026-5001", "USB-C Enterprise Dock", "40", "4,000.00", "1,60,000.00", "2026-12-08"),
    ]
    for fname, vendor, po, desc, qty, unit_p, total, inv_date in specs:
        p = SYNTHETIC_DOCS_DIR / fname
        c = canvas.Canvas(str(p), pagesize=A4)
        inv_no = fname.replace(".pdf", "")
        _draw_pdf_header(c, "TAX INVOICE", f"{vendor}", inv_no)
        c.setFillColor(colors.HexColor("#0F172A"))
        c.setFont("Helvetica", 10)
        c.drawString(42, h - 135, f"Invoice Number: {inv_no}  |  Invoice Date: {inv_date}  |  PO: {po}")
        c.drawString(42, h - 160, f"Description: {desc}  |  Qty: {qty}  |  Unit Price: INR {unit_p}")
        c.setFont("Helvetica-Bold", 11)
        c.drawString(42, h - 190, f"Total Amount: INR {total}")
        c.save()
        paths[inv_no] = p

    return paths
