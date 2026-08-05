"""
Delivery Agent.

Trách nhiệm:
1. Truy vấn thông tin thời gian giao hàng từ DB.
2. Gọi Qwen để phân tích: đơn hàng có giao trễ không, và ai chịu trách nhiệm.
"""

import json
from datetime import datetime
from src.utils.db_helper import OlistDatabase
from src.utils.llm_helper import call_qwen

DATE_FORMATS = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"]

SYSTEM_PROMPT = """You are the Delivery Agent in an e-commerce dispute resolution system.

Your tasks:
1. Determine if the order was delivered late:
   - is_late_delivery = true if order_delivered_customer_date > order_estimated_delivery_date.
2. Calculate the number of days late (days_late = 0 if not late).
3. Determine carrier_on_time:
   - true: order_delivered_carrier_date <= shipping_limit_date for ALL items.
   - false: order_delivered_carrier_date > shipping_limit_date for AT LEAST ONE item.
   - null: if order_delivered_carrier_date is missing/null.

Rules:
- Compare timestamps literally as string values; do not adjust timezones.
- If order_delivered_customer_date is null/missing -> is_delivered = false, and you cannot conclude it was delivered late.

Return raw JSON only (no markdown, no explanation):
{
  "is_delivered": <true/false>,
  "is_late_delivery": <true/false>,
  "days_late": <int>,
  "carrier_on_time": <true/false/null>,
  "delivered_customer_date": "<string or null>",
  "estimated_delivery_date": "<string or null>",
  "delivered_carrier_date": "<string or null>",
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


def run(order_id: str, db: OlistDatabase) -> dict:
    order = db.get_order(order_id)
    if order is None:
        return {
            "order_id": order_id,
            "error": "order_not_found",
            "is_delivered": False,
            "is_late_delivery": False,
            "days_late": 0,
            "carrier_on_time": None,
            "delivered_customer_date": None,
            "estimated_delivery_date": None,
            "delivered_carrier_date": None,
        }

    items = db.get_order_items(order_id)

    # Pre-compute
    delivered_customer_str = str(order.get("order_delivered_customer_date") or "")
    estimated_str = str(order.get("order_estimated_delivery_date") or "")
    carrier_str = str(order.get("order_delivered_carrier_date") or "")

    delivered_customer_dt = _parse_dt(delivered_customer_str)
    estimated_dt = _parse_dt(estimated_str)
    carrier_dt = _parse_dt(carrier_str)

    is_delivered = delivered_customer_dt is not None
    is_late_delivery = bool(is_delivered and estimated_dt and delivered_customer_dt > estimated_dt)
    days_late = (delivered_customer_dt - estimated_dt).days if is_late_delivery else 0

    carrier_on_time = None
    if carrier_dt and items:
        carrier_on_time = all(
            _parse_dt(i.get("shipping_limit_date")) is None
            or carrier_dt <= _parse_dt(i.get("shipping_limit_date"))
            for i in items
        )

    item_shipping = [
        {
            "order_item_id": i.get("order_item_id"),
            "seller_id": i.get("seller_id"),
            "shipping_limit_date": str(i.get("shipping_limit_date") or ""),
        }
        for i in items
    ]

    user_prompt = f"""Analyze delivery timing for the order:

order_id: {order_id}
order_status: {order.get('order_status')}
order_delivered_customer_date: {delivered_customer_str or 'null'}
order_estimated_delivery_date: {estimated_str or 'null'}
order_delivered_carrier_date: {carrier_str or 'null'}

Shipping limits per item:
{json.dumps(item_shipping, ensure_ascii=False, indent=2)}

Pre-analysis:
- is_delivered: {is_delivered}
- is_late_delivery: {is_late_delivery}
- days_late: {days_late}
- carrier_on_time: {carrier_on_time}

Confirm or adjust the analysis and return JSON according to the requested schema."""

    try:
        raw = call_qwen(user_prompt, SYSTEM_PROMPT)
        clean = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        llm_result = json.loads(clean)

        return {
            "order_id": order_id,
            "is_delivered": llm_result.get("is_delivered", is_delivered),
            "is_late_delivery": llm_result.get("is_late_delivery", is_late_delivery),
            "days_late": llm_result.get("days_late", days_late),
            "carrier_on_time": llm_result.get("carrier_on_time", carrier_on_time),
            "delivered_customer_date": llm_result.get("delivered_customer_date", delivered_customer_str or None),
            "estimated_delivery_date": llm_result.get("estimated_delivery_date", estimated_str or None),
            "delivered_carrier_date": llm_result.get("delivered_carrier_date", carrier_str or None),
            "reasoning": llm_result.get("reasoning", ""),
            "llm_called": True,
        }
    except Exception as e:
        return {
            "order_id": order_id,
            "is_delivered": is_delivered,
            "is_late_delivery": is_late_delivery,
            "days_late": days_late,
            "carrier_on_time": carrier_on_time,
            "delivered_customer_date": delivered_customer_str or None,
            "estimated_delivery_date": estimated_str or None,
            "delivered_carrier_date": carrier_str or None,
            "reasoning": f"[LLM fallback - error: {e}]",
            "llm_called": False,
        }
