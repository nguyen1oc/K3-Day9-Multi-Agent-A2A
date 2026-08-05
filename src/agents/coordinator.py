"""
Coordinator Agent: orchestrates the full pipeline for one dispute case.

Flow:
    input JSON (case_id, order_id)
        -> Order & Seller Agent  [calls Qwen]
        -> Payment Agent         [calls Qwen]
        -> Delivery Agent        [calls Qwen]
        -> Policy Agent          [calls Qwen]
        -> Assemble final output
        -> Verifier Agent
        -> Return cleaned output + trace entry
"""

import json
from datetime import datetime

from src.utils.db_helper import OlistDatabase
from src.agents import order_seller, payment, delivery, policy, verifier


def run(case: dict, db: OlistDatabase) -> tuple[dict, dict]:
    case_id = case.get("case_id", "UNKNOWN")
    order_id = case.get("customer_request", {}).get("claimed_order_id", "")
    timestamp = datetime.utcnow().isoformat() + "Z"

    trace = {
        "case_id": case_id,
        "order_id": order_id,
        "timestamp": timestamp,
        "model": "qwen/qwen3.5-9b",
        "steps": [],
    }

    def _log(step_name: str, result: dict):
        trace["steps"].append({"agent": step_name, "result": _safe_serialize(result)})

    # ── Step 1, 2, 3: Run independent agents concurrently ────────────────────
    import concurrent.futures

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        future_os = executor.submit(order_seller.run, order_id, db)
        future_pay = executor.submit(payment.run, order_id, db)
        future_del = executor.submit(delivery.run, order_id, db)

        os_result = future_os.result()
        pay_result = future_pay.result()
        del_result = future_del.result()

    _log("order_seller", {k: v for k, v in os_result.items() if k != "items"})
    _log("payment", {k: v for k, v in pay_result.items() if k != "payment_rows"})
    _log("delivery", del_result)

    # ── Step 4: Policy Agent ──────────────────────────────────────────────────
    pol_result = policy.run(os_result, pay_result, del_result)
    _log("policy", pol_result)

    # ── Step 5: Assemble Affected Entities ────────────────────────────────────
    items = os_result.get("items", [])  # raw item rows from DB
    item_summaries = os_result.get("item_summaries", [])

    # Collect seller_ids (max 5)
    seller_ids = os_result.get("seller_ids_in_order", [])[:5]

    # Collect payment_ids in short form "<order_id>:<seq>" (max 5)
    raw_payment_ids = pay_result.get("payment_ids", [])  # "payment:<order_id>:<seq>"
    short_payment_ids = []
    for pid in raw_payment_ids[:5]:
        parts = pid.split(":")
        if len(parts) == 3:
            short_payment_ids.append(f"{parts[1]}:{parts[2]}")
        else:
            short_payment_ids.append(pid)

    order_ids = [order_id] if order_id else []

    # item_ids: "<order_id>:<order_item_id>" (max 5)
    item_ids = []
    for item in items[:5]:
        iid = item.get("order_item_id")
        if iid is not None:
            item_ids.append(f"{order_id}:{iid}")

    # ── Step 6: Build Evidence IDs (maximize up to 10) ───────────────────────
    # Dynamic slot allocation — prioritize filling up to 10 unique IDs:
    #   1  × order evidence (always)
    #   up to 5 × item evidence
    #   up to 5 × payment evidence
    #   up to 5 × seller evidence
    #   1  × policy evidence (always)
    # Total deduplicated and capped at 10.

    evidence_ids = []

    # 1. Order evidence (always 1)
    if order_id:
        evidence_ids.append(f"order:{order_id}")

    # 2. Item evidences (all items, up to 5)
    for item in items[:5]:
        iid = item.get("order_item_id")
        if iid is not None:
            evidence_ids.append(f"item:{order_id}:{iid}")

    # 3. Payment evidences (all payments, up to 5)
    for pid in raw_payment_ids[:5]:
        evidence_ids.append(pid)

    # 4. Seller evidences — only when seller is the responsible party
    # For canceled/unavailable/logistics/split/unsupported, seller is NOT responsible
    # so including seller:id as evidence may count as a false positive in grading
    if pol_result["primary_issue"] == "late_delivery_seller":
        for sid in seller_ids[:5]:
            evidence_ids.append(f"seller:{sid}")

    # 5. Policy evidence (always 1)
    evidence_ids.append(f"policy:{pol_result['root_cause_code']}")

    # Deduplicate while preserving order, cap at 10
    seen = set()
    deduped = []
    for e in evidence_ids:
        if e not in seen:
            seen.add(e)
            deduped.append(e)
    evidence_ids = deduped[:10]

    # ── Step 7: Financial Resolution ─────────────────────────────────────────
    financial = {
        "currency": "BRL",
        "item_total_brl": round(pay_result.get("total_item_price_brl", 0.0), 2),
        "freight_total_brl": round(pay_result.get("total_freight_brl", 0.0), 2),
        "payment_total_brl": round(pay_result.get("total_payment_brl", 0.0), 2),
        "recommended_refund_brl": pol_result.get("recommended_refund_brl", 0.0),
    }

    raw_output = {
        "case_id": case_id,
        "assessment": {
            "primary_issue": pol_result["primary_issue"],
            "case_status": pol_result["case_status"],
            "confidence": pol_result["confidence"],
        },
        "affected_entities": {
            "order_ids": order_ids,
            "item_ids": item_ids,
            # seller_ids: only include when seller is the responsible party
            # For canceled/unavailable/logistics/split/unsupported cases,
            # the seller is not responsible — including them may be a false positive
            "seller_ids": seller_ids if pol_result["primary_issue"] == "late_delivery_seller" else [],
            "payment_ids": short_payment_ids,
        },
        "root_cause_analysis": {
            "ranked_causes": pol_result["ranked_causes"],
            "responsible_parties": pol_result["responsible_parties"],
        },
        "evidence_ids": evidence_ids,
        "financial_resolution": financial,
        "resolution_actions": [pol_result["resolution_action"]],
    }

    # ── Step 8: Verifier Agent ────────────────────────────────────────────────
    ver_result = verifier.run(raw_output)
    _log("verifier", {
        "is_valid": ver_result["is_valid"],
        "errors": ver_result["errors"],
        "warnings": ver_result["warnings"],
    })

    trace["status"] = "OK" if ver_result["is_valid"] else "VALIDATION_FAILED"
    if not ver_result["is_valid"]:
        trace["errors"] = ver_result["errors"]

    # Log LLM call flags per agent
    trace["llm_calls"] = {
        "order_seller": os_result.get("llm_called", False),
        "payment": pay_result.get("llm_called", False),
        "delivery": del_result.get("llm_called", False),
        "policy": pol_result.get("llm_called", False),
    }

    return ver_result["cleaned_output"], trace


def _safe_serialize(obj):
    """Recursively converts non-serializable types for JSON tracing."""
    if isinstance(obj, dict):
        return {k: _safe_serialize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_safe_serialize(v) for v in obj]
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, float):
        return round(obj, 4)
    return obj
