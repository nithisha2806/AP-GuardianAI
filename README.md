# AP Guardian AI 2.0

> **"An AI that sees every document, connects every transaction, remembers every incident and protects every payment."**

AP Guardian AI 2.0 is a multimodal, stateful, self-learning financial investigation and fraud-detection platform built for Accounts Payable operations. It combines **Multimodal Document Intelligence** (`google-genai` VLM + `Docling` + `PyMuPDF` + `RapidOCR`), **Official Python MCP SDK ERP Tools**, **LangGraph Stateful Orchestration with Persistent Checkpoints & Human-in-the-Loop Interrupts**, **Vectorize Hindsight Long-Term Memory** (`retain`, `recall`, `reflect`), and **Neo4j GraphRAG Relationship Intelligence**.

---

## Architecture Diagram

```mermaid
flowchart LR
  UI["React + TypeScript + Tailwind UI\n(18 Views + Split-Screen BBox Viewer)"]
  API["FastAPI Backend\n(REST + SSE + Decimal Math + RBAC)"]
  LG["LangGraph Investigation Engine\n(12 Nodes + interrupt() + Checkpointer)"]
  DOC["Document Intelligence\n(Docling + PyMuPDF + RapidOCR + Gemini/Qwen Adapter)"]
  MCP["Official Python MCP Server\n(MCPServer: 11 Read + 6 Gated Write Tools)"]
  DB[("PostgreSQL / SQLAlchemy\nSource of Truth + Audit + Checkpoints")]
  HS[("Hindsight Memory\nretain / recall / reflect + Conflict Detection")]
  NG[("Neo4j + GraphRAG\nEntity & Anomaly Graph")]
  COM["Resend / Gmail + Twilio Voice\n(Human-Gated External Actions)"]

  UI <--> API
  API --> LG
  LG --> DOC
  LG <--> MCP
  MCP <--> DB
  API <--> DB
  LG <--> HS
  LG <--> NG
  LG --> COM
```

---

## LangGraph Multi-Agent Workflow

```mermaid
flowchart TD
  S(["START"]) --> DOC["Document Intelligence Agent\n(PDF/Image + Real BBoxes)"]
  DOC --> MCP["ERP MCP Retrieval Agent\n(FastMCP/MCPServer Read Tools)"]
  MCP --> VAL["Financial & Contract Validation Agent\n(Decimal 3-Way Match, Splitting, Duplicates)"]
  VAL --> VND["Vendor & BEC Security Agent\n(Lookalike Domain & Bank Change Check)"]
  VND --> HS["Hindsight Memory Agent\n(Recall + Reflect + Conflict Check)"]
  HS --> GR["Neo4j GraphRAG Agent\n(Shared Bank/Address & Shell Detection)"]
  GR --> FR["Fraud & Forensics Risk Agent\n(Contradictions & Priority Score)"]
  FR --> PROP["Resolution Proposal Agent\n(Partial Pay / Debit / Draft Email / Voice Prep)"]
  PROP --> COND{"Human Approval\nRequired?"}
  COND -- Yes --> HITL["Human Approval Interrupt()\n(Persisted Checkpoint)"]
  COND -- No --> ACT["Verified Action Agent\n(RBAC + Approval-Gated MCP Writes)"]
  HITL --> ACT
  ACT --> RET["Hindsight Retention Agent\n(Retain Verified Decision)"]
  RET --> AUD["Audit & Forensic Chain Agent\n(8-Stage Immutable Evidence Chain)"]
  AUD --> E(["END"])
```

---

## MCP ERP Server (`backend/mcp_server/server.py`)

Built using the official Python `mcp` SDK (`MCPServer` / `FastMCP`) with parameterized SQLAlchemy queries, Pydantic validation, tenant `org_id` isolation, RBAC enforcement, and immutable `AuditEvent` logging:

- **11 Read Tools**: `get_vendor_details`, `get_vendor_history`, `get_purchase_order`, `get_purchase_order_items`, `get_goods_receipt`, `get_contract_terms`, `get_invoice_history`, `get_payment_status`, `get_approval_policy`, `get_vendor_change_history`, `search_similar_transactions`.
- **6 Controlled Action Tools**: `create_exception_case`, `request_human_review`, `draft_vendor_email`, `submit_verified_invoice_correction` (requires APPROVED `HumanApprovalRequest` + `AP_MANAGER`/`CFO`), `record_reviewer_decision`, `prepare_payment_adjustment` (never executes autonomous fund transfers).

Run standalone MCP server:
```bash
python -m backend.mcp_server.server
```

---

## Hindsight Self-Learning Memory (`backend/services/hindsight_service.py`)

- **Bank Isolation**: Vendor memories live in `{org_id}-vendor-{vendor_id}` and policy observations live in `{org_id}-policy`.
- **Core Operations**:
  - `retain`: Stores human-verified resolutions, contract pricing decisions, and false-positive feedback.
  - `recall`: Retrieves isolated vendor/policy memories prior to investigating new exceptions.
  - `reflect`: Synthesizes patterns and runs **Memory Conflict Detection** against current contracts and active policies (`POL-V2`).
- **Memory vs No-Memory Comparison**: `POST /api/v1/invoices/{id}/compare-memory` runs both `NO_MEMORY` and `STANDARD` modes on the same invoice and diffs the findings.

---

## Neo4j Graph Schema

- **Node Labels**: `Vendor`, `Invoice`, `PurchaseOrder`, `GoodsReceipt`, `Contract`, `BankAccount`, `TaxIdentifier`, `PaymentRecord`, `Project`, `ApprovedContact`, `HistoricalException`.
- **Relationships**: `VENDOR_SUBMITTED_INVOICE`, `INVOICE_REFERENCES_PO`, `PO_HAS_GOODS_RECEIPT`, `VENDOR_HAS_BANK_ACCOUNT`, `INVOICE_GOVERNED_BY_CONTRACT`, `INVOICE_HAS_EXCEPTION`, `PAYMENT_SETTLES_INVOICE`, `VENDOR_HAS_APPROVED_CONTACT`, `SUSPICIOUS_BANK_CHANGE_REQUEST`.
- **Anomaly Detectors**: Shared bank accounts across unrelated vendors, shared physical addresses, repeated identical amounts, and unverified bank changes.

---

## Database Schema (PostgreSQL / SQLAlchemy)

Core tables in `backend/models.py`: `organizations`, `vendors`, `vendor_change_history`, `documents`, `extracted_fields`, `field_corrections`, `contracts`, `purchase_orders`, `purchase_order_items`, `goods_receipts`, `goods_receipt_items`, `invoices`, `invoice_line_items`, `approval_policies`, `investigation_runs`, `exception_cases`, `human_approval_requests`, `email_messages`, `voice_verification_calls`, `audit_events`, `hindsight_local_memories`.

---

## Setup & Running Locally

### 1. Configure Environment
```bash
cp .env.example .env
# Fill in any external keys you have: GEMINI_API_KEY, DATABASE_URL, HINDSIGHT_API_URL,
# HINDSIGHT_API_KEY, NEO4J_URI, RESEND_API_KEY, TWILIO_ACCOUNT_SID, etc.
```

### 2. Start Backend (FastAPI)
```bash
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --port 8000
```

### 3. Start Frontend (React + TypeScript + Tailwind)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` and visit **Judge Demo & Forensics** (`/demo`).

### 4. Run Automated Tests
```bash
python -m pytest -v backend/tests/test_ap_guardian.py
```

---

## Key REST API Endpoints

- `GET /api/v1/health` & `GET /api/v1/integrations/status` — System & live integration diagnostics
- `GET /api/v1/dashboard/overview` — Real-time KPIs, root-cause exposure, early-pay discounts
- `POST /api/v1/documents/upload` & `POST /api/v1/fields/{id}/correct` — Multimodal parsing & traceable corrections
- `POST /api/v1/invoices/{id}/investigate` & `POST /api/v1/invoices/{id}/compare-memory` — Run LangGraph & Memory comparison
- `POST /api/v1/approvals/{thread_id}/decide` — Resume paused LangGraph checkpoint via `Command(resume=...)`
- `GET /api/v1/mcp/traces` — Inspect live MCP tool calls
- `POST /api/v1/memory/query` — Hindsight Recall & Reflect
- `POST /api/v1/graph/query` — Neo4j / GraphRAG relationship queries
- `POST /api/v1/emails/{id}/approve-send` & `POST /api/v1/webhooks/email-reply` — Human-gated email & reply ingestion
- `POST /api/v1/voice-calls/initiate` & `POST /api/v1/voice-calls/{id}/outcome` — Trusted-contact voice verification
- `POST /api/v1/demo/launch/{scenario}` — One-click Judge Demo Scenarios (`scenario_a`, `scenario_b`, `scenario_c`, `splitting`)

---

## Future Roadmap
- ERP Webhook Connectors (SAP S/4HANA, NetSuite, TallyPrime) over Streamable HTTP MCP.
- Multi-currency FX variance intelligence and automated GST/VAT tax-credit reconciliation.
- Continuous Hindsight offline reflection jobs for quarterly vendor risk scorecards.
