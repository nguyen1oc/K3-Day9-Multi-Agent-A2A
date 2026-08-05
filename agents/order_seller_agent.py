from typing import Dict, Any, List

class OrderSellerAgent:
    def process(self, order_data: Dict[str, Any]) -> Dict[str, Any]:
        order = order_data.get("order", {})
        items = order_data.get("items", [])
        
        order_status = order.get("order_status")
        carrier_date = order.get("order_delivered_carrier_date")
        
        seller_handoff_late = False
        late_sellers = []
        all_sellers = set()

        for item in items:
            seller_id = item.get("seller_id")
            if seller_id:
                all_sellers.add(seller_id)
            
            shipping_limit = item.get("shipping_limit_date")
            if carrier_date and shipping_limit and carrier_date > shipping_limit:
                seller_handoff_late = True
                if seller_id and seller_id not in late_sellers:
                    late_sellers.append(seller_id)

        return {
            "order_status": order_status,
            "carrier_date": carrier_date,
            "seller_handoff_late": seller_handoff_late,
            "late_sellers": late_sellers,
            "all_sellers": list(all_sellers),
            "item_count": len(items)
        }
