from typing import Dict, Any

class OrderSellerAgent:
    """Agent responsible for examining Order status, Items, Sellers, and Shipping Limit Dates."""
    
    def analyze(self, order_context: Dict[str, Any]) -> Dict[str, Any]:
        order = order_context.get("order", {})
        items = order_context.get("items", [])
        
        order_status = order.get("order_status", "")
        is_canceled = (order_status == "canceled")
        is_unavailable = (order_status == "unavailable")
        
        seller_ids = list(dict.fromkeys([item["seller_id"] for item in items if item.get("seller_id")]))
        item_ids = [f"{order['order_id']}:{item['order_item_id']}" for item in items]
        
        # Check shipping limit date for each item
        carrier_date = order.get("order_delivered_carrier_date", "")
        seller_delivered_late = False
        late_sellers = []
        
        for item in items:
            limit_date = item.get("shipping_limit_date", "")
            if carrier_date and limit_date and carrier_date > limit_date:
                seller_delivered_late = True
                if item["seller_id"] not in late_sellers:
                    late_sellers.append(item["seller_id"])
                    
        return {
            "order_id": order.get("order_id", ""),
            "order_status": order_status,
            "is_canceled": is_canceled,
            "is_unavailable": is_unavailable,
            "item_ids": item_ids,
            "seller_ids": seller_ids,
            "seller_delivered_late": seller_delivered_late,
            "late_sellers": late_sellers,
            "items_count": len(items)
        }
