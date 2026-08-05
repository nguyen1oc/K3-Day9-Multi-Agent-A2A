from typing import Dict, Any

class PaymentAgent:
    def process(self, order_data: Dict[str, Any]) -> Dict[str, Any]:
        payments = order_data.get("payments", [])
        payment_count = len(payments)
        
        item_total = order_data.get("item_total_brl", 0.0)
        freight_total = order_data.get("freight_total_brl", 0.0)
        payment_total = order_data.get("payment_total_brl", 0.0)

        expected_total = item_total + freight_total
        diff = abs(payment_total - expected_total)
        reconciled = (diff <= 0.10)

        return {
            "payment_count": payment_count,
            "item_total_brl": item_total,
            "freight_total_brl": freight_total,
            "payment_total_brl": payment_total,
            "expected_total_brl": round(expected_total, 2),
            "reconciled": reconciled,
            "diff_brl": round(diff, 2)
        }
