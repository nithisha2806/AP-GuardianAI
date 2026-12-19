# AP Guardian AI 2.0 — Demo Walkthroughs & Submission Kit

## 1. Three Signature Scenario Walkthroughs

### Scenario A: Handwritten Proof-of-Delivery Intelligence (`INV-2026-1001`)
1. **Trigger**: Click **Investigate Everything** on Scenario A in Judge Demo Mode (`/demo`).
2. **Visual Extraction**: Document Intelligence parses `INV-2026-1001.pdf` (100 laptops @ INR 45,000 = INR 45,00,000) and runs RapidOCR on scanned `GRN-2026-1001.png`, locating the handwritten ink remark `"12 boxes damaged, 88 accepted."` with real normalized bounding box coordinates.
3. **3-Way Match & Contradiction**: Deterministic `Decimal` math flags `INR 5,40,000.00` disputed value (`12 * 45,000`) and recommends `INR 39,60,000.00` partial payment per `MSA-APEX-2026` Clause 6.4.
4. **HITL Interrupt**: LangGraph pauses at `WAITING_HUMAN`. Open **Investigation Workspace** (`/investigate/INV-2026-1001`) to see the bounding box highlight on the GRN scan, then approve in **Human Approval Centre** (`/approvals`) to resume the checkpoint and retain the resolution in Hindsight.

### Scenario B: Business Email Compromise & Bank Change (`INV-2026-2002`)
1. **Trigger**: Launch Scenario B in Judge Demo Mode.
2. **Forensic Detection**: Vendor Security Agent compares incoming `accounts@vendor-billing.co` against approved `vendor-billing.com` (high string similarity lookalike) and detects an unauthorized bank switch from `HDFC ****4821` to `ICICI ****9904`.
3. **Safety Enforcement**: Payment is placed on hold (`ON_HOLD`), the suspicious callback phone inside the email (`+91-90000-11223`) is ignored, and a `CFO`-only approval interrupt + trusted-contact Twilio Voice verification request to registered VP Finance `Rajesh Menon` is staged in `/voice`.

### Scenario C: Contract Pricing Dispute & Hindsight Self-Learning (`INV-2026-3003`)
1. **Trigger**: Click **Memory vs No-Memory** or **Investigate Everything** on Scenario C (`INV-2026-3003`).
2. **Contract vs Invoice**: `CNT-ABC-2026` Clause 4.2 specifies `INR 1,000.00/unit` for `250` units (`INR 2,50,000`), while Invoice bills `INR 1,200.00/unit` (`INR 3,00,000` — an exact **`INR 50,000.00` discrepancy**).
3. **Hindsight Recall**: Hindsight recalls prior verified incident `INV-2025-8812` from isolated bank `org-acme-001-vendor-VND-ABC-03`, proving the vendor has a recurring pricing discrepancy pattern.
4. **Human-Gated Email & Reply**: Review and approve the drafted clarification email in `/fraud`, simulate the vendor's reply via the webhook, and approve the final resolution to retain it in Hindsight.

---

## 2. 3-Minute Live Demo Script

- **0:00–0:30 (Problem & Architecture)**: Introduce AP Guardian AI 2.0 on the Executive Dashboard. Highlight why static OCR/rules fail when fraud spans scanned handwritten GRNs, lookalike email domains, multi-vendor shell graphs, and historical memory.
- **0:30–1:15 (Scenario A — Multimodal + Split-Screen BBox)**: Launch Scenario A -> open Split-Screen Workspace -> click the GRN tab -> click `handwritten_damage_remark` to highlight `"12 boxes damaged, 88 accepted."` directly on the scanned receipt -> show the ₹5,40,000 contradiction and live MCP tool traces.
- **1:15–1:55 (Scenario B — BEC + Voice + Neo4j Graph)**: Launch Scenario B -> inspect the BEC Forensic Report (`vendor-billing.com` vs `vendor-billing.co`) -> open Voice Verification Centre showing trusted-contact-only call initiation -> show Financial Relationship Graph detecting shared bank accounts (`Vertex` & `Orion`).
- **1:55–2:40 (Scenario C — Hindsight Memory vs No-Memory + HITL Checkpoint)**: Run **Memory vs No-Memory** on `INV-2026-3003` (₹50,000 overcharge) -> show `without_hindsight` vs `with_hindsight` recalling `INV-2025-8812` -> click **Approve & Resume** in Human Approval Centre -> show LangGraph resuming from its persisted checkpoint and retaining the new verified decision in Hindsight.
- **2:40–3:00 (Closing)**: Show Analytics & Evaluation metrics and Settings integration diagnostics. "One financial incident teaches the agent; the next incident proves that it learned."

---

## 3. Demo Video Script (Narrated Voiceover)

- **Scene 1 (Hook)**: "Accounts Payable teams lose millions every year not because they lack rules, but because evidence lives in silos: a handwritten note on a scanned receipt, a one-letter typo in a vendor email domain, a pricing clause buried in a PDF contract, and a dispute your team already solved six months ago."
- **Scene 2 (Visual Intelligence)**: "Meet AP Guardian AI 2.0. When a vendor bills for 100 laptops, our multimodal engine reads both the PDF invoice and the scanned warehouse receipt—grounding the handwritten '12 boxes damaged, 88 accepted' remark to exact pixel coordinates."
- **Scene 3 (Security & Graph)**: "When a lookalike domain `vendor-billing.co` tries to hijack an ₹18.5 lakh remittance, AP Guardian cross-checks master ERP records over Model Context Protocol, traverses our Neo4j relationship graph, freezes the payment, and stages a CFO-authorized voice verification call to the vendor's pre-registered VP of Finance."
- **Scene 4 (Hindsight Self-Learning)**: "Most importantly, AP Guardian learns using Vectorize Hindsight. On a ₹50,000 contract overcharge from ABC Technologies, we run the investigation with and without memory side-by-side. With Hindsight, the agent immediately recalls the prior verified ruling from November, drafts a human-approved vendor clarification email, pauses at a durable LangGraph checkpoint, and retains the confirmed decision for every future invoice."

---

## 4. Article Draft

**Title**: *Building AP Guardian AI 2.0: Teaching an Accounts Payable Agent to See, Connect, and Remember with Hindsight, LangGraph, MCP, and GraphRAG*

Enterprise Accounts Payable exceptions are fundamentally multi-document contradiction problems. An invoice might be mathematically valid on paper while contradicting a handwritten warehouse remark, an active contract clause, or a subtle lookalike email domain.

In AP Guardian AI 2.0, we treated contradictions and memory as first-class architectural primitives:
1. **Coordinate-Grounded Multimodal Extraction**: Instead of trusting ungrounded LLM text, we combine `Docling`, `PyMuPDF`, `RapidOCR`, and a swappable `google-genai` VLM adapter so every extracted field carries a page number, confidence score, and real bounding box (or an explicit manual-review flag).
2. **Least-Privilege ERP Access via Official MCP**: Rather than giving agents raw SQL access, our FastMCP server exposes 11 read tools and 6 RBAC- and human-authorization-gated action tools backed by SQLAlchemy and an append-only audit log.
3. **Durable Human-in-the-Loop Workflows with LangGraph**: Every investigation runs as a 12-node stateful `StateGraph` that pauses cleanly with `interrupt()` whenever discrepancies exceed configurable policy thresholds, resuming via `Command(resume=...)` across refreshes and restarts.
4. **Genuine Self-Learning via Hindsight**: Isolated per-organization and per-vendor memory banks execute `recall` and `reflect` before risk scoring—with built-in Memory Conflict Detection—and `retain` only after an authorized human confirms the resolution.

---

## 5. Social Media Post Draft

> Just built **AP Guardian AI 2.0** for the AI Agents That Learn Using Hindsight hackathon!
>
> One financial incident teaches the agent. The next incident proves that it learned.
> - Reads scanned handwritten GRNs & PDF contracts with real coordinate bounding boxes (Docling + RapidOCR + Gemini VLM)
> - Catches `vendor-billing.com` vs `vendor-billing.co` BEC bank hijacks + trusted-contact Twilio Voice checks
> - Queries ERP records securely via Official Python **MCP** SDK
> - Pauses on **LangGraph** checkpoints for CFO/Manager approval
> - Learns across incidents with **Vectorize Hindsight** (`retain`, `recall`, `reflect` + Memory vs No-Memory diff) & **Neo4j GraphRAG**
>
> #AIAgents #Hindsight #LangGraph #MCP #GraphRAG #FinTech #CyberSecurity
