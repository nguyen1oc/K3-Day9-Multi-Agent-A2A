from typing import Dict, Any

class DeliveryAgent:
    def process(self, order_data: Dict[str, Any]) -> Dict[str, Any]:
        order = order_data.get("order", {})
        customer_date = order.get("order_delivered_customer_date")
        estimated_date = order.get("order_estimated_delivery_date")
        
        delivered_late = False
        if customer_date and estimated_date:
            delivered_late = (customer_date > estimated_date)

        return {
            "customer_delivered_date": customer_date,
            "estimated_delivery_date": estimated_date,
            "delivered_late": delivered_late
        }
