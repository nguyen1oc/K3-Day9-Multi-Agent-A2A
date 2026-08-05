"""
Order & Seller Agent.

Trách nhiệm:
1. Truy vấn dữ liệu đơn hàng và sản phẩm từ DB.
2. Gọi Qwen để phân tích: trạng thái đơn, seller vi phạm shipping_limit_date.
3. Trả về kết quả phân tích có cấu trúc.
"""

import json
from datetime import datetime
from src.utils.db_helper import OlistDatabase
from src.utils.llm_helper import call_qwen

DATE_FORMATS = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"]

SYSTEM_PROMPT = """You are the Order & Seller Agent in an e-commerce dispute resolution system.

Your tasks:
1. Analyze the order status (canceled / unavailable / delivered / etc.).
2. Determine if the seller(s) violated their shipping_limit_date:
   - A seller is late/violating if order_delivered_carrier_date > shipping_limit_date for any item belonging to them.
3. List all seller_ids present in the order.

Important rules:
- Only use the provided data. Do not assume or extrapolate.
- If order_delivered_carrier_date is null/missing -> carrier_on_time = null, and you cannot conclude the seller was late.
- Compare timestamps literally as string values; do not adjust timezones.

Return raw JSON only (no markdown, no explanation):
{
  "order_status": "<status>",
  "is_canceled": <true/false>,
  "is_unavailable": <true/false>,
  "delivered_carrier_date": "<ISO string or null>",
  "late_sellers": ["<seller_id>", ...],
  "seller_ids_in_order": ["<seller_id>", ...],
  "item_summary": [
    {
      "order_item_id": <int>,
      "seller_id": "<id>",
      "price": <float>,
      "freight_value": <float>,
      "shipping_limit_date": "<string>",
      "seller_late": <true/false>
    }
  ],
  "reasoning": "<brief explanation in English>"
}"""


def _parse_dt(value) -> datetime | None:
    if not value or isinstance(value, float):
        return None
    value = str(value).strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


def _deterministic_analysis(order: dict, items: list) -> dict:
    """Deterministic logical analysis to bundle in the prompt for Qwen."""
    status = str(order.get("order_status", "")).strip().lower()
    delivered_carrier_str = str(order.get("order_delivered_carrier_date", "") or "")
    delivered_carrier_dt = _parse_dt(delivered_carrier_str)

    item_summaries = []
    late_sellers = []
    seller_ids_in_order = []

    for item in items:
        seller_id = str(item.get("seller_id", "")).strip()
        if seller_id and seller_id not in seller_ids_in_order:
            seller_ids_in_order.append(seller_id)

        shipping_limit_str = str(item.get("shipping_limit_date", "") or "")
        shipping_limit_dt = _parse_dt(shipping_limit_str)

        seller_late = False
        if delivered_carrier_dt and shipping_limit_dt:
            seller_late = delivered_carrier_dt > shipping_limit_dt

        if seller_late and seller_id and seller_id not in late_sellers:
            late_sellers.append(seller_id)

        item_summaries.append({
            "order_item_id": item.get("order_item_id"),
            "seller_id": seller_id,
            "price": round(float(item.get("price", 0) or 0), 2),
            "freight_value": round(float(item.get("freight_value", 0) or 0), 2),
            "shipping_limit_date": shipping_limit_str,
            "seller_late": seller_late,
        })

    return {
        "order_status": status,
        "is_canceled": (status == "canceled"),
        "is_unavailable": (status == "unavailable"),
        "delivered_carrier_date": delivered_carrier_str or None,
        "late_sellers": late_sellers,
        "seller_ids_in_order": seller_ids_in_order,
        "item_summaries": item_summaries,
    }


def run(order_id: str, db: OlistDatabase) -> dict:
    order = db.get_order(order_id)
    if order is None:
        return {
            "order_id": order_id,
            "error": "order_not_found",
            "order_status": None,
            "is_canceled": False,
            "is_unavailable": False,
            "delivered_carrier_date": None,
            "items": [],
            "late_sellers": [],
            "seller_ids_in_order": [],
        }

    items = db.get_order_items(order_id)
    pre = _deterministic_analysis(order, items)

    # Build prompt with actual data for Qwen
    user_prompt = f"""Analyze the following order:

order_id: {order_id}
order_status: {order.get('order_status')}
order_purchase_timestamp: {order.get('order_purchase_timestamp')}
order_delivered_carrier_date: {order.get('order_delivered_carrier_date')}
order_delivered_customer_date: {order.get('order_delivered_customer_date')}
order_estimated_delivery_date: {order.get('order_estimated_delivery_date')}

Items list:
{json.dumps(pre['item_summaries'], ensure_ascii=False, indent=2)}

Pre-analysis from database (for reference):
- is_canceled: {pre['is_canceled']}
- is_unavailable: {pre['is_unavailable']}
- delivered_carrier_date: {pre['delivered_carrier_date']}
- late_sellers detected: {pre['late_sellers']}

Confirm or adjust the analysis and return JSON according to the requested schema."""

    try:
        raw = call_qwen(user_prompt, SYSTEM_PROMPT)
        # Strip markdown code blocks nếu có
        clean = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        llm_result = json.loads(clean)

        return {
            "order_id": order_id,
            "order_status": llm_result.get("order_status", pre["order_status"]),
            "is_canceled": llm_result.get("is_canceled", pre["is_canceled"]),
            "is_unavailable": llm_result.get("is_unavailable", pre["is_unavailable"]),
            "delivered_carrier_date": llm_result.get("delivered_carrier_date"),
            "items": items,  # raw items for coordinator to use
            "item_summaries": llm_result.get("item_summary", pre["item_summaries"]),
            "late_sellers": llm_result.get("late_sellers", pre["late_sellers"]),
            "seller_ids_in_order": llm_result.get("seller_ids_in_order", pre["seller_ids_in_order"]),
            "reasoning": llm_result.get("reasoning", ""),
            "llm_called": True,
        }
    except Exception as e:
        # Fallback: trả về kết quả phân tích sơ bộ nếu LLM lỗi
        return {
            "order_id": order_id,
            "order_status": pre["order_status"],
            "is_canceled": pre["is_canceled"],
            "is_unavailable": pre["is_unavailable"],
            "delivered_carrier_date": pre["delivered_carrier_date"],
            "items": items,
            "item_summaries": pre["item_summaries"],
            "late_sellers": pre["late_sellers"],
            "seller_ids_in_order": pre["seller_ids_in_order"],
            "reasoning": f"[LLM fallback - error: {e}]",
            "llm_called": False,
        }
