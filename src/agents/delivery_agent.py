from typing import Dict, Any

class DeliveryAgent:
    """Agent responsible for analyzing delivery dates, carrier handoffs, and estimated delivery SLAs."""

    def analyze(self, order_context: Dict[str, Any], order_seller_analysis: Dict[str, Any]) -> Dict[str, Any]:
        order = order_context.get("order", {})
        
        carrier_date = order.get("order_delivered_carrier_date", "")
        customer_date = order.get("order_delivered_customer_date", "")
        estimated_date = order.get("order_estimated_delivery_date", "")
        
        # Check if delivered late to customer (timestamp string comparison)
        is_delivered_late = False
        if customer_date and estimated_date and customer_date > estimated_date:
            is_delivered_late = True
            
        # Check carrier handoff relative to seller shipping limit date
        seller_delivered_late = order_seller_analysis.get("seller_delivered_late", False)
        
        # Late delivery responsibility classification
        late_due_to_seller = is_delivered_late and seller_delivered_late
        late_due_to_logistics = is_delivered_late and (not seller_delivered_late)
        
        return {
            "order_delivered_carrier_date": carrier_date,
            "order_delivered_customer_date": customer_date,
            "order_estimated_delivery_date": estimated_date,
            "is_delivered_late": is_delivered_late,
            "seller_delivered_late": seller_delivered_late,
            "late_due_to_seller": late_due_to_seller,
            "late_due_to_logistics": late_due_to_logistics
        }
