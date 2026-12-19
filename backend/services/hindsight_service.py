import datetime as dt
import re
import uuid
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.config import settings
from backend.models import ApprovalPolicy, AuditEvent, Contract, HindsightLocalMemory


class HindsightService:
    """
    Hindsight Self-Learning Memory Service (Vectorize Hindsight SDK + strict org/vendor bank isolation).
    Uses live `hindsight_client.Hindsight` (`create_bank`, `aretain`, `arecall`, `areflect`) when
    HINDSIGHT_API_URL is configured; otherwise uses an explicitly labelled local mirror (`HINDSIGHT_LOCAL_MIRROR`)
    with identical bank isolation and conflict-detection semantics.
    """

    def _get_client(self):
        if not settings.hindsight_api_url:
            return None
        from hindsight_client import Hindsight

        kwargs: Dict[str, Any] = {"base_url": settings.hindsight_api_url}
        if settings.hindsight_api_key:
            kwargs["api_key"] = settings.hindsight_api_key
        return Hindsight(**kwargs)

    @staticmethod
    def vendor_bank_id(org_id: str, vendor_id: str) -> str:
        return f"{org_id}-vendor-{vendor_id}"

    @staticmethod
    def policy_bank_id(org_id: str) -> str:
        return f"{org_id}-policy"

    async def retain(
        self,
        db: Session,
        org_id: str,
        vendor_id: Optional[str],
        content: str,
        memory_type: str = "VERIFIED_RESOLUTION",
        source_invoice_id: Optional[str] = None,
        source_contract_ref: Optional[str] = None,
        verified: bool = True,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        bank_id = self.vendor_bank_id(org_id, vendor_id) if vendor_id else self.policy_bank_id(org_id)
        backend_mode = "HINDSIGHT_LOCAL_MIRROR"
        live_error: Optional[str] = None

        client = self._get_client()
        if client is not None:
            try:
                try:
                    client.create_bank(
                        bank_id=bank_id,
                        name=f"AP Guardian Memory Bank ({bank_id})",
                        mission="Retain verified AP investigation resolutions, contract pricing rulings, and fraud outcomes.",
                    )
                except Exception:
                    pass
                await client.aretain(bank_id=bank_id, content=content)
                backend_mode = "HINDSIGHT_API"
            except Exception as exc:
                live_error = str(exc)

        mem = HindsightLocalMemory(
            id=f"MEM-{uuid.uuid4().hex[:10].upper()}",
            org_id=org_id,
            vendor_id=vendor_id,
            bank_id=bank_id,
            operation="RETAIN",
            memory_type=memory_type,
            content=content,
            source_invoice_id=source_invoice_id,
            source_contract_ref=source_contract_ref,
            verified=verified,
            metadata_json={**(metadata or {}), **({"live_fallback_reason": live_error} if live_error else {})},
            hindsight_backend=backend_mode,
        )
        db.add(mem)
        db.add(
            AuditEvent(
                id=f"AUD-{uuid.uuid4().hex[:10].upper()}",
                org_id=org_id,
                entity_type="HINDSIGHT_MEMORY",
                entity_id=mem.id,
                action="HINDSIGHT_RETAIN",
                actor="HINDSIGHT_AGENT",
                actor_role="SYSTEM_AGENT",
                details_json={"bank_id": bank_id, "backend": backend_mode, "verified": verified, "source_invoice_id": source_invoice_id},
            )
        )
        db.commit()
        return {
            "id": mem.id,
            "operation": "RETAIN",
            "bank_id": bank_id,
            "backend": backend_mode,
            "verified": verified,
            "content": content,
        }

    async def recall(
        self,
        db: Session,
        org_id: str,
        vendor_id: Optional[str],
        query: str,
        include_policy_bank: bool = True,
        limit: int = 8,
    ) -> Dict[str, Any]:
        allowed_banks = []
        if vendor_id:
            allowed_banks.append(self.vendor_bank_id(org_id, vendor_id))
        if include_policy_bank or not vendor_id:
            allowed_banks.append(self.policy_bank_id(org_id))

        backend_mode = "HINDSIGHT_LOCAL_MIRROR"
        live_memories: List[Dict[str, Any]] = []
        client = self._get_client()

        if client is not None:
            try:
                for b_id in allowed_banks:
                    res = await client.arecall(bank_id=b_id, query=query)
                    for item in getattr(res, "results", []) or []:
                        live_memories.append({
                            "id": getattr(item, "id", f"HS-{uuid.uuid4().hex[:8]}"),
                            "bank_id": b_id,
                            "memory_type": str(getattr(item, "type", "EXPERIENCE")),
                            "content": getattr(item, "text", str(item)),
                            "verified": True,
                            "source_invoice_id": None,
                            "source_contract_ref": None,
                            "backend": "HINDSIGHT_API",
                            "relevance_score": 0.92,
                        })
                backend_mode = "HINDSIGHT_API"
            except Exception:
                live_memories = []

        # Query strictly org + bank isolated local mirror records (also provides structured provenance for UI)
        q_tokens = set(re.findall(r"[a-z0-9\-]+", (query or "").lower()))
        rows = (
            db.query(HindsightLocalMemory)
            .filter(
                HindsightLocalMemory.org_id == org_id,
                HindsightLocalMemory.bank_id.in_(allowed_banks),
                HindsightLocalMemory.operation == "RETAIN",
            )
            .order_by(HindsightLocalMemory.created_at.desc())
            .all()
        )

        scored: List[Dict[str, Any]] = []
        for r in rows:
            # Strict cross-vendor isolation guard
            if vendor_id and r.vendor_id and r.vendor_id != vendor_id:
                continue
            r_tokens = set(re.findall(r"[a-z0-9\-]+", (r.content or "").lower()))
            overlap = len(q_tokens & r_tokens)
            score = round(min(0.99, 0.45 + (overlap / max(1, len(q_tokens))) * 0.54), 2)
            scored.append({
                "id": r.id,
                "bank_id": r.bank_id,
                "vendor_id": r.vendor_id,
                "memory_type": r.memory_type,
                "content": r.content,
                "verified": r.verified,
                "source_invoice_id": r.source_invoice_id,
                "source_contract_ref": r.source_contract_ref,
                "metadata": r.metadata_json,
                "backend": r.hindsight_backend,
                "relevance_score": score,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            })
        scored.sort(key=lambda x: x["relevance_score"], reverse=True)
        merged = (live_memories + scored)[:limit]

        return {
            "operation": "RECALL",
            "org_id": org_id,
            "vendor_id": vendor_id,
            "allowed_banks": allowed_banks,
            "backend": backend_mode,
            "results": merged,
        }

    async def reflect(
        self,
        db: Session,
        org_id: str,
        vendor_id: Optional[str],
        query: str,
        current_contract: Optional[Contract] = None,
        current_policy: Optional[ApprovalPolicy] = None,
    ) -> Dict[str, Any]:
        recall_out = await self.recall(db, org_id, vendor_id, query)
        memories = recall_out["results"]
        backend_mode = recall_out["backend"]
        reflection_text = ""

        client = self._get_client()
        if client is not None and vendor_id:
            try:
                ans = await client.areflect(bank_id=self.vendor_bank_id(org_id, vendor_id), query=query)
                reflection_text = str(ans)
                backend_mode = "HINDSIGHT_API"
            except Exception:
                reflection_text = ""

        # Conflict Detection against current verified contract & active policy
        conflicts: List[Dict[str, Any]] = []
        for m in memories:
            meta = m.get("metadata") or {}
            # 1. Policy drift / outdated policy check
            if meta.get("policy_version") and current_policy and int(meta["policy_version"]) < current_policy.version:
                conflicts.append({
                    "memory_id": m["id"],
                    "conflict_type": "POLICY_DRIFT",
                    "detail": (
                        f"Recalled rule references superseded Policy v{meta['policy_version']} "
                        f"(tolerance {meta.get('price_variance_tolerance_pct')}%), whereas active Policy v{current_policy.version} "
                        f"enforces {current_policy.price_variance_tolerance_pct}% tolerance. Prioritizing current verified policy."
                    ),
                })
            # 2. Contract price conflict check
            if current_contract and meta.get("verified_unit_price"):
                mem_price = Decimal(str(meta["verified_unit_price"]))
                for clause in current_contract.pricing_clauses_json or []:
                    cur_price = Decimal(str(clause.get("unit_price", "0")))
                    if cur_price > 0 and mem_price != cur_price:
                        conflicts.append({
                            "memory_id": m["id"],
                            "conflict_type": "CONTRACT_PRICE_CONFLICT",
                            "detail": (
                                f"Historical memory recorded INR {mem_price:,.2f} whereas active contract {current_contract.contract_number} "
                                f"specifies INR {cur_price:,.2f}. Prioritizing current contract and requesting human review."
                            ),
                        })

        if not reflection_text:
            if not memories:
                reflection_text = "No prior vendor or policy incidents found in isolated Hindsight memory banks."
            else:
                top_summaries = [f"- [{m.get('source_invoice_id') or m.get('source_contract_ref') or m['bank_id']}] {m['content']}" for m in memories[:3]]
                reflection_text = "Hindsight Reflection across verified historical incidents:\n" + "\n".join(top_summaries)
                if conflicts:
                    reflection_text += f"\nWARNING: {len(conflicts)} memory conflict(s) detected against active contract/policy; current verified evidence governs."

        return {
            "operation": "REFLECT",
            "backend": backend_mode,
            "memories_used": memories,
            "reflection": reflection_text,
            "conflicts": conflicts,
            "conflict_detected": len(conflicts) > 0,
            "ai_hypothesis_disclaimer": "Memory insights inform investigation context only; never treated as autonomous financial approval.",
        }


hindsight_service = HindsightService()
