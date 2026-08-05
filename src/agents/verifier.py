"""
Verifier Agent.

Trách nhiệm:
1. Kiểm tra schema và tính hợp lệ của output bằng code (deterministic).
2. Gọi Qwen để xem xét tổng thể output, phát hiện mâu thuẫn logic mà code không bắt được.
3. Trả về kết quả kiểm định + output đã được chuẩn hóa.
"""

import json
import re
from src.utils.llm_helper import call_qwen

VALID_PRIMARY_ISSUES = {
    "canceled_order_paid",
    "unavailable_order_paid",
    "late_delivery_seller",
    "late_delivery_logistics",
    "valid_split_payment",
    "unsupported_late_claim",
}

VALID_CASE_STATUSES = {"action_required", "no_action"}

VALID_ROOT_CAUSES = {
    "SELLER_HANDOFF_AFTER_LIMIT",
    "CARRIER_DELIVERED_AFTER_ESTIMATE",
    "ORDER_CANCELED_AFTER_PAYMENT",
    "ORDER_UNAVAILABLE_AFTER_PAYMENT",
    "MULTIPLE_PAYMENTS_RECONCILED",
    "DELIVERY_WITHIN_ESTIMATE",
}

EVIDENCE_ID_PATTERNS = [
    re.compile(r"^order:[a-z0-9]+$"),
    re.compile(r"^item:[a-z0-9]+:\d+$"),
    re.compile(r"^payment:[a-z0-9]+:\d+$"),
    re.compile(r"^seller:[a-z0-9]+$"),
    re.compile(r"^policy:[A-Z_]+$"),
]

SYSTEM_PROMPT = """You are the Verifier Agent in an e-commerce dispute resolution system.

Your task: Review the complete processing output of a dispute case and detect logical inconsistencies.

Logical checks to perform:
1. case_status vs recommended_refund_brl:
   - "action_required" must be accompanied by recommended_refund_brl > 0.
   - "no_action" must be accompanied by recommended_refund_brl = 0.
2. primary_issue vs resolution_actions:
   - "canceled_order_paid" / "unavailable_order_paid" -> "issue_full_refund"
   - "late_delivery_seller" / "late_delivery_logistics" -> "refund_freight"
   - "valid_split_payment" -> "explain_valid_split_payment"
   - "unsupported_late_claim" -> "reject_late_refund"
3. primary_issue vs responsible_parties:
   - If primary_issue has no responsible party -> responsible_parties must be empty.
   - If "late_delivery_seller" -> responsible_parties must have party_type = "seller".
4. root_cause_code vs primary_issue:
   - Must match the official mapping exactly.
5. confidence must be a float in [0.0, 1.0].

Return raw JSON only (no markdown, no explanation):
{
  "logic_valid": <true/false>,
  "logic_issues": ["<description of logic issue if any>", ...],
  "suggested_fixes": {
    "case_status": "<suggested value if wrong, or null>",
    "recommended_refund_brl": <suggested value if wrong, or null>,
    "resolution_actions": ["<suggested action if wrong>"] | null,
    "confidence": <suggested value if wrong, or null>
  },
  "overall_assessment": "<brief comment>"
}"""


def _is_valid_evidence_id(eid: str) -> bool:
    return any(p.match(eid) for p in EVIDENCE_ID_PATTERNS)


def _truncate(lst: list, max_len: int) -> list:
    return lst[:max_len]


def _schema_check(output: dict) -> tuple[list, list]:
    """Check schema deterministically via code. Returns (errors, warnings)."""
    errors = []
    warnings = []

    required_keys = [
        "case_id", "assessment", "affected_entities",
        "root_cause_analysis", "evidence_ids",
        "financial_resolution", "resolution_actions",
    ]
    for key in required_keys:
        if key not in output:
            errors.append(f"Missing required key: '{key}'")

    if errors:
        return errors, warnings

    # assessment
    assessment = output.get("assessment", {})
    if assessment.get("primary_issue") not in VALID_PRIMARY_ISSUES:
        errors.append(f"Invalid primary_issue: '{assessment.get('primary_issue')}'")
    if assessment.get("case_status") not in VALID_CASE_STATUSES:
        errors.append(f"Invalid case_status: '{assessment.get('case_status')}'")
    confidence = assessment.get("confidence", -1)
    if not isinstance(confidence, (int, float)) or not (0 <= confidence <= 1):
        errors.append(f"confidence must be in [0, 1], got: {confidence}")

    # entity limits
    entities = output.get("affected_entities", {})
    for field in ["order_ids", "item_ids", "seller_ids", "payment_ids"]:
        lst = entities.get(field, [])
        if len(lst) > 5:
            warnings.append(f"affected_entities.{field} truncated from {len(lst)} to 5")
            entities[field] = _truncate(lst, 5)

    # root_cause_analysis
    rca = output.get("root_cause_analysis", {})
    ranked = rca.get("ranked_causes", [])
    if len(ranked) > 3:
        warnings.append(f"ranked_causes truncated from {len(ranked)} to 3")
        rca["ranked_causes"] = _truncate(ranked, 3)
    for cause in rca.get("ranked_causes", []):
        if cause.get("cause_code") not in VALID_ROOT_CAUSES:
            errors.append(f"Invalid cause_code: '{cause.get('cause_code')}'")
    parties = rca.get("responsible_parties", [])
    if len(parties) > 3:
        warnings.append(f"responsible_parties truncated from {len(parties)} to 3")
        rca["responsible_parties"] = _truncate(parties, 3)

    # evidence_ids
    evidence = output.get("evidence_ids", [])
    if len(evidence) > 10:
        warnings.append(f"evidence_ids truncated from {len(evidence)} to 10")
        evidence = _truncate(evidence, 10)
    invalid_evidence = [e for e in evidence if not _is_valid_evidence_id(e)]
    if invalid_evidence:
        errors.append(f"Invalid evidence ID format: {invalid_evidence}")
    output["evidence_ids"] = evidence

    # financial_resolution
    fin = output.get("financial_resolution", {})
    for field in ["item_total_brl", "freight_total_brl", "payment_total_brl", "recommended_refund_brl"]:
        val = fin.get(field)
        if val is None:
            errors.append(f"financial_resolution.{field} is missing")
        elif not isinstance(val, (int, float)) or val < 0:
            errors.append(f"financial_resolution.{field} must be non-negative, got: {val}")

    # resolution_actions
    actions = output.get("resolution_actions", [])
    if len(actions) > 5:
        warnings.append(f"resolution_actions truncated from {len(actions)} to 5")
        output["resolution_actions"] = _truncate(actions, 5)

    return errors, warnings


def run(output: dict) -> dict:
    out = json.loads(json.dumps(output, default=str))

    # ── Step 1: Schema validation (code-based) ───────────────────────────────
    errors, warnings = _schema_check(out)

    # ── Step 2: Logic validation (Qwen-based) ────────────────────────────────
    llm_called = False
    llm_issues = []
    suggested_fixes = {}

    if not errors:
        user_prompt = f"""Review the logic of the following case processing output:

{json.dumps(out, ensure_ascii=False, indent=2)}

Detect logical inconsistencies and return JSON according to the requested schema."""

        try:
            raw = call_qwen(user_prompt, SYSTEM_PROMPT)
            clean = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            llm_result = json.loads(clean)
            llm_called = True

            logic_valid = llm_result.get("logic_valid", True)
            llm_issues = llm_result.get("logic_issues", [])
            suggested_fixes = llm_result.get("suggested_fixes", {})

            # Ghi nhận các vấn đề logic phát hiện bởi LLM dưới dạng cảnh báo
            if llm_issues:
                warnings.extend([f"[LLM] {issue}" for issue in llm_issues])

        except Exception as e:
            warnings.append(f"LLM verifier skipped: {e}")

    is_valid = len(errors) == 0
    return {
        "is_valid": is_valid,
        "errors": errors,
        "warnings": warnings,
        "llm_called": llm_called,
        "llm_issues": llm_issues,
        "cleaned_output": out,  # Trả về output gốc không bị sửa đổi bởi LLM
    }
