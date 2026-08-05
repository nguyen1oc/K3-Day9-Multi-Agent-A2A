"""
Payment Agent.

Trách nhiệm:
1. Truy vấn dữ liệu thanh toán và items từ DB.
2. Gọi Qwen để đối soát: tổng thanh toán so với giá trị hàng + phí ship.
3. Phát hiện split payment và đánh giá tính hợp lệ.
"""

import json
from src.utils.db_helper import OlistDatabase
from src.utils.llm_helper import call_qwen

SPLIT_PAYMENT_TOLERANCE_BRL = 0.10

SYSTEM_PROMPT = """You are the Payment Agent in an e-commerce dispute resolution system.

Your tasks:
1. Calculate the total paid amount by the customer (sum of payment_value across all payment rows).
2. Calculate the total expected amount = sum of price + sum of freight_value for all items in the order.
3. Calculate the difference (payment_diff) = |total_payment - expected_total|.
4. Determine is_payment_matched: true if difference is <= 0.10 BRL.
5. Determine is_split_payment: true if there are 2 or more payment rows (different payment_sequential values).

Rules:
- payment_value represents the amount of each payment row, not each installment.
- Round all monetary values to 2 decimal places.
- Use only the provided data.

Return raw JSON only (no markdown, no explanation):
{
  "payment_count": <int>,
  "total_payment_brl": <float>,
  "total_item_price_brl": <float>,
  "total_freight_brl": <float>,
  "expected_total_brl": <float>,
  "payment_diff_brl": <float>,
  "is_payment_matched": <true/false>,
  "is_split_payment": <true/false>,
  "payment_ids": ["payment:<order_id>:<seq>", ...],
  "reasoning": "<brief explanation in English>"
}"""


def run(order_id: str, db: OlistDatabase) -> dict:
    payments = db.get_order_payments(order_id)
    items = db.get_order_items(order_id)

    # Pre-compute for verification/fallback
    total_payment = round(sum(float(p.get("payment_value", 0) or 0) for p in payments), 2)
    total_price = round(sum(float(i.get("price", 0) or 0) for i in items), 2)
    total_freight = round(sum(float(i.get("freight_value", 0) or 0) for i in items), 2)
    expected_total = round(total_price + total_freight, 2)
    payment_diff = round(abs(total_payment - expected_total), 2)
    is_payment_matched = payment_diff <= SPLIT_PAYMENT_TOLERANCE_BRL
    is_split_payment = len(payments) >= 2
    payment_ids_pre = [f"payment:{order_id}:{p.get('payment_sequential')}" for p in payments]

    # Prepare clean/compact data for LLM
    payment_rows = [
        {
            "payment_sequential": p.get("payment_sequential"),
            "payment_type": p.get("payment_type"),
            "payment_installments": p.get("payment_installments"),
            "payment_value": round(float(p.get("payment_value", 0) or 0), 2),
        }
        for p in payments
    ]
    item_rows = [
        {
            "order_item_id": i.get("order_item_id"),
            "price": round(float(i.get("price", 0) or 0), 2),
            "freight_value": round(float(i.get("freight_value", 0) or 0), 2),
        }
        for i in items
    ]

    user_prompt = f"""Reconcile payments for the order:

order_id: {order_id}

Payments list:
{json.dumps(payment_rows, ensure_ascii=False, indent=2)}

Items list:
{json.dumps(item_rows, ensure_ascii=False, indent=2)}

Pre-analysis:
- total_payment_brl: {total_payment}
- total_item_price_brl: {total_price}
- total_freight_brl: {total_freight}
- expected_total_brl: {expected_total}
- payment_diff_brl: {payment_diff}
- is_payment_matched: {is_payment_matched}
- is_split_payment: {is_split_payment}

Confirm or adjust the analysis and return JSON according to the requested schema."""

    try:
        raw = call_qwen(user_prompt, SYSTEM_PROMPT)
        clean = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        llm_result = json.loads(clean)

        return {
            "order_id": order_id,
            "payment_rows": payments,
            "payment_count": llm_result.get("payment_count", len(payments)),
            "total_payment_brl": llm_result.get("total_payment_brl", total_payment),
            "total_item_price_brl": llm_result.get("total_item_price_brl", total_price),
            "total_freight_brl": llm_result.get("total_freight_brl", total_freight),
            "expected_total_brl": llm_result.get("expected_total_brl", expected_total),
            "payment_diff_brl": llm_result.get("payment_diff_brl", payment_diff),
            "is_payment_matched": llm_result.get("is_payment_matched", is_payment_matched),
            "is_split_payment": llm_result.get("is_split_payment", is_split_payment),
            "payment_ids": llm_result.get("payment_ids", payment_ids_pre),
            "reasoning": llm_result.get("reasoning", ""),
            "llm_called": True,
        }
    except Exception as e:
        return {
            "order_id": order_id,
            "payment_rows": payments,
            "payment_count": len(payments),
            "total_payment_brl": total_payment,
            "total_item_price_brl": total_price,
            "total_freight_brl": total_freight,
            "expected_total_brl": expected_total,
            "payment_diff_brl": payment_diff,
            "is_payment_matched": is_payment_matched,
            "is_split_payment": is_split_payment,
            "payment_ids": payment_ids_pre,
            "reasoning": f"[LLM fallback - error: {e}]",
            "llm_called": False,
        }
