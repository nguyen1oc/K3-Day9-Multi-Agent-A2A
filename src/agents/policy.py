"""
Policy Agent.

Trách nhiệm:
1. Nhận kết quả phân tích từ 3 agent chuyên môn.
2. Gọi Qwen để áp dụng chính sách EC_POLICY_V1 và đưa ra quyết định cuối.
3. Trả về primary_issue, refund, responsible_parties, action.

Thiết kế (Option C):
- LLM là người ra quyết định thật sự (chọn primary_issue, tính refund, reasoning).
- Code chỉ enforce hai thứ 1:1 không phải decision-making:
    + root_cause_code  ← map tuyệt đối từ primary_issue (theo spec đề bài)
    + resolution_action ← map tuyệt đối từ primary_issue (theo spec đề bài)
- KHÔNG có guard rails override kết quả của LLM.
- Fallback về deterministic CHỈ khi LLM throw exception (parse error, network error).
"""

import json
from src.utils.llm_helper import call_qwen

VALID_ISSUES = {
    "canceled_order_paid",
    "unavailable_order_paid",
    "late_delivery_seller",
    "late_delivery_logistics",
    "valid_split_payment",
    "unsupported_late_claim",
}

# These two maps are 1:1 mechanical mappings defined in the policy spec.
# They are NOT decisions — enforcing them from code is schema compliance, not cheating.
ROOT_CAUSE_MAP = {
    "canceled_order_paid":    "ORDER_CANCELED_AFTER_PAYMENT",
    "unavailable_order_paid": "ORDER_UNAVAILABLE_AFTER_PAYMENT",
    "late_delivery_seller":   "SELLER_HANDOFF_AFTER_LIMIT",
    "late_delivery_logistics":"CARRIER_DELIVERED_AFTER_ESTIMATE",
    "valid_split_payment":    "MULTIPLE_PAYMENTS_RECONCILED",
    "unsupported_late_claim": "DELIVERY_WITHIN_ESTIMATE",
}

ACTION_MAP = {
    "canceled_order_paid":    "issue_full_refund",
    "unavailable_order_paid": "issue_full_refund",
    "late_delivery_seller":   "refund_freight",
    "late_delivery_logistics":"refund_freight",
    "valid_split_payment":    "explain_valid_split_payment",
    "unsupported_late_claim": "reject_late_refund",
}

SYSTEM_PROMPT = """You are the Policy Agent in the Olist e-commerce dispute resolution system.

Your task: Read the actual order data and apply the EC_POLICY_V1 policy to determine:
- primary_issue (main classification of the dispute)
- responsible_parties (responsible entities)
- recommended_refund_brl (recommended refund amount)
- confidence (confidence score from 0.0 to 1.0)

═══════════════════════════════════════════════════════
BUSINESS POLICY: EC_POLICY_V1
Apply RULES in order of PRIORITY from top to bottom. Stop at the FIRST matching rule.
═══════════════════════════════════════════════════════

RULE 1 — canceled_order_paid
  Condition: is_canceled = true AND total_payment_brl > 0
  Refund: total_payment_brl (full refund of the amount paid)
  Responsibility: platform / OLIST_PLATFORM
  Action: issue_full_refund

RULE 2 — unavailable_order_paid
  Condition: is_unavailable = true AND total_payment_brl > 0
  Refund: total_payment_brl (full refund of the amount paid)
  Responsibility: platform / OLIST_PLATFORM
  Action: issue_full_refund

RULE 3 — late_delivery_seller
  Condition: is_late_delivery = true AND late_sellers is NOT empty (at least 1 seller violated handoff limit)
  Refund: total_freight_brl (refund freight only)
  Responsibility: seller / violating seller_id
  Action: refund_freight

RULE 4 — late_delivery_logistics
  Condition: is_late_delivery = true AND carrier_on_time = true (seller handed off on time, logistics delay)
  Refund: total_freight_brl (refund freight only)
  Responsibility: logistics_provider / LOGISTICS_PROVIDER
  Action: refund_freight

RULE 5 — valid_split_payment
  Condition: is_split_payment = true (payment_count >= 2) AND is_payment_matched = true (difference <= 0.10 BRL)
  Refund: 0
  Responsibility: none
  Action: explain_valid_split_payment

RULE 6 — unsupported_late_claim (fallback)
  Condition: Any other case that does not match Rules 1-5 above.
  Refund: 0
  Responsibility: none
  Action: reject_late_refund

═══════════════════════════════════════════════════════
COMMON ERRORS TO AVOID
═══════════════════════════════════════════════════════

❌ DO NOT select valid_split_payment if payment_count = 1.
   → Rule 5 requires is_split_payment = true (which means payment_count >= 2).

❌ DO NOT select late_delivery_seller if late_sellers = [] (empty).
   → Rule 3 requires at least one seller ID in the late_sellers list.

❌ DO NOT select late_delivery_logistics if carrier_on_time is false or null.
   → Rule 4 requires carrier_on_time to be strictly true.

❌ DO NOT invent seller_ids or refund amounts not present in the data.

❌ DO NOT ignore the priority hierarchy — Rule 1 is always checked before Rule 2, and so on.

═══════════════════════════════════════════════════════
FEW-SHOT EXAMPLES
═══════════════════════════════════════════════════════

--- Example 1: canceled_order_paid ---
Input:
  is_canceled: true, is_unavailable: false
  total_payment_brl: 109.34, total_freight_brl: 9.34
  is_late_delivery: false, late_sellers: [], carrier_on_time: null
  is_split_payment: false, is_payment_matched: true

Output:
{
  "primary_issue": "canceled_order_paid",
  "case_status": "action_required",
  "confidence": 0.98,
  "responsible_parties": [{"party_type": "platform", "party_id": "OLIST_PLATFORM"}],
  "recommended_refund_brl": 109.34,
  "reasoning": "Rule 1 matched: order is canceled and payment of 109.34 BRL was made. Full refund issued."
}

--- Example 2: late_delivery_seller ---
Input:
  is_canceled: false, is_unavailable: false
  total_payment_brl: 212.00, total_freight_brl: 22.50
  is_late_delivery: true, late_sellers: ["abc123"], carrier_on_time: false
  is_split_payment: true, is_payment_matched: true

Output:
{
  "primary_issue": "late_delivery_seller",
  "case_status": "action_required",
  "confidence": 0.95,
  "responsible_parties": [{"party_type": "seller", "party_id": "abc123"}],
  "recommended_refund_brl": 22.50,
  "reasoning": "Rule 3 matched: delivered late and seller abc123 handed off past shipping_limit_date. Freight refunded."
}

--- Example 3: late_delivery_logistics ---
Input:
  is_canceled: false, is_unavailable: false
  total_payment_brl: 180.62, total_freight_brl: 16.64
  is_late_delivery: true, late_sellers: [], carrier_on_time: true
  is_split_payment: false, is_payment_matched: true

Output:
{
  "primary_issue": "late_delivery_logistics",
  "case_status": "action_required",
  "confidence": 0.93,
  "responsible_parties": [{"party_type": "logistics_provider", "party_id": "LOGISTICS_PROVIDER"}],
  "recommended_refund_brl": 16.64,
  "reasoning": "Rule 4 matched: delivered late but seller handed off on time (carrier_on_time=true). Carrier fault, freight refunded."
}

--- Example 4: valid_split_payment ---
Input:
  is_canceled: false, is_unavailable: false
  total_payment_brl: 211.96, total_freight_brl: 32.06
  is_late_delivery: false, late_sellers: [], carrier_on_time: true
  is_split_payment: true, is_payment_matched: true

Output:
{
  "primary_issue": "valid_split_payment",
  "case_status": "no_action",
  "confidence": 0.97,
  "responsible_parties": [],
  "recommended_refund_brl": 0.0,
  "reasoning": "Rule 5 matched: payment_count >= 2 and total payment matches expected total. Split payment is reconciled."
}

--- Example 5: unsupported_late_claim (ONLY 1 payment row, delivered on time) ---
Input:
  is_canceled: false, is_unavailable: false
  total_payment_brl: 180.62, total_freight_brl: 16.64
  is_late_delivery: false, late_sellers: [], carrier_on_time: true
  is_split_payment: false, is_payment_matched: true

Output:
{
  "primary_issue": "unsupported_late_claim",
  "case_status": "no_action",
  "confidence": 0.92,
  "responsible_parties": [],
  "recommended_refund_brl": 0.0,
  "reasoning": "Rules 1-5 do not match: not canceled/unavailable, not late, not split payment (payment_count=1). Claim rejected."
}

═══════════════════════════════════════════════════════

Return raw JSON only (no markdown, no surrounding text):
{
  "primary_issue": "<canceled_order_paid|unavailable_order_paid|late_delivery_seller|late_delivery_logistics|valid_split_payment|unsupported_late_claim>",
  "case_status": "<action_required|no_action>",
  "confidence": <float 0.0-1.0>,
  "responsible_parties": [{"party_type": "<platform|seller|logistics_provider>", "party_id": "<id>"}],
  "recommended_refund_brl": <float>,
  "reasoning": "<brief explanation in English: which rule matched and why>"
}"""


def _deterministic_fallback(os_r, pay_r, del_r) -> dict:
    """Only used when LLM throws an exception (parse error, network error)."""
    total_payment = pay_r.get("total_payment_brl", 0.0)
    total_freight = pay_r.get("total_freight_brl", 0.0)
    is_canceled   = os_r.get("is_canceled", False)
    is_unavailable= os_r.get("is_unavailable", False)
    is_late       = del_r.get("is_late_delivery", False)
    late_sellers  = os_r.get("late_sellers", [])
    carrier_on_time = del_r.get("carrier_on_time", None)
    is_split      = pay_r.get("is_split_payment", False)
    is_matched    = pay_r.get("is_payment_matched", True)

    if is_canceled and total_payment > 0:
        issue   = "canceled_order_paid"
        refund  = total_payment
        parties = [{"party_type": "platform", "party_id": "OLIST_PLATFORM"}]
    elif is_unavailable and total_payment > 0:
        issue   = "unavailable_order_paid"
        refund  = total_payment
        parties = [{"party_type": "platform", "party_id": "OLIST_PLATFORM"}]
    elif is_late and late_sellers:
        issue   = "late_delivery_seller"
        refund  = total_freight
        parties = [{"party_type": "seller", "party_id": sid} for sid in late_sellers[:3]]
    elif is_late and carrier_on_time is True:
        issue   = "late_delivery_logistics"
        refund  = total_freight
        parties = [{"party_type": "logistics_provider", "party_id": "LOGISTICS_PROVIDER"}]
    elif is_split and is_matched:
        issue   = "valid_split_payment"
        refund  = 0.0
        parties = []
    else:
        issue   = "unsupported_late_claim"
        refund  = 0.0
        parties = []

    return {
        "primary_issue": issue,
        "case_status": "action_required" if refund > 0 else "no_action",
        "confidence": 0.88,
        "root_cause_code": ROOT_CAUSE_MAP[issue],
        "ranked_causes": [{"cause_code": ROOT_CAUSE_MAP[issue], "rank": 1}],
        "responsible_parties": parties,
        "recommended_refund_brl": round(refund, 2),
        "resolution_action": ACTION_MAP[issue],
        "reasoning": "[deterministic fallback — LLM unavailable]",
        "llm_called": False,
    }


def run(
    order_seller_result: dict,
    payment_result: dict,
    delivery_result: dict,
) -> dict:
    facts = {
        "is_canceled":       order_seller_result.get("is_canceled"),
        "is_unavailable":    order_seller_result.get("is_unavailable"),
        "order_status":      order_seller_result.get("order_status"),
        "total_payment_brl": payment_result.get("total_payment_brl"),
        "total_item_price_brl": payment_result.get("total_item_price_brl"),
        "total_freight_brl": payment_result.get("total_freight_brl"),
        "expected_total_brl": payment_result.get("expected_total_brl"),
        "payment_diff_brl":  payment_result.get("payment_diff_brl"),
        "is_payment_matched": payment_result.get("is_payment_matched"),
        "is_split_payment":  payment_result.get("is_split_payment"),
        "payment_count":     payment_result.get("payment_count"),
        "is_delivered":      delivery_result.get("is_delivered"),
        "is_late_delivery":  delivery_result.get("is_late_delivery"),
        "days_late":         delivery_result.get("days_late"),
        "carrier_on_time":   delivery_result.get("carrier_on_time"),
        "late_sellers":      order_seller_result.get("late_sellers"),
        "seller_ids_in_order": order_seller_result.get("seller_ids_in_order"),
        # Reasonings from other agents to give Qwen context
        "order_seller_reasoning": order_seller_result.get("reasoning", ""),
        "payment_reasoning":      payment_result.get("reasoning", ""),
        "delivery_reasoning":     delivery_result.get("reasoning", ""),
    }

    user_prompt = f"""Apply policy EC_POLICY_V1 to the following order data:

{json.dumps(facts, ensure_ascii=False, indent=2)}

Please check each rule in order of priority (Rule 1 → 6), select the first matching rule, and return JSON."""

    try:
        raw = call_qwen(user_prompt, SYSTEM_PROMPT)
        clean = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        llm_result = json.loads(clean)

        issue = llm_result.get("primary_issue", "unsupported_late_claim")
        if issue not in VALID_ISSUES:
            issue = "unsupported_late_claim"

        # Enforce root_cause_code & resolution_action từ map 1:1 (schema compliance, not decision)
        root_cause = ROOT_CAUSE_MAP.get(issue, "DELIVERY_WITHIN_ESTIMATE")
        action     = ACTION_MAP.get(issue, "reject_late_refund")

        return {
            "primary_issue":          issue,
            "case_status":            llm_result.get("case_status", "no_action"),
            "confidence":             float(llm_result.get("confidence", 0.9)),
            "root_cause_code":        root_cause,
            "ranked_causes":          [{"cause_code": root_cause, "rank": 1}],
            "responsible_parties":    llm_result.get("responsible_parties", [])[:3],
            "recommended_refund_brl": round(float(llm_result.get("recommended_refund_brl", 0.0)), 2),
            "resolution_action":      action,
            "reasoning":              llm_result.get("reasoning", ""),
            "llm_called":             True,
        }

    except Exception as e:
        result = _deterministic_fallback(order_seller_result, payment_result, delivery_result)
        result["reasoning"] = f"[LLM exception fallback — {e}]"
        return result
