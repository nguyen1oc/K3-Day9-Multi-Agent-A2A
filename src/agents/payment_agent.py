from typing import Dict, Any

class PaymentAgent:
    """Agent responsible for examining Payment rows and reconciling totals with item + freight values."""
    
    def analyze(self, order_context: Dict[str, Any]) -> Dict[str, Any]:
        order_id = order_context.get("order", {}).get("order_id", "")
        payments = order_context.get("payments", [])
        financials = order_context.get("financials", {})
        
        payment_ids = [f"{order_id}:{p['payment_sequential']}" for p in payments]
        payment_count = len(payments)
        
        item_total = financials.get("item_total_brl", 0.0)
        freight_total = financials.get("freight_total_brl", 0.0)
        payment_total = financials.get("payment_total_brl", 0.0)
        
        expected_total = round(item_total + freight_total, 2)
        diff = abs(payment_total - expected_total)
        
        # Check if split payment reconciles within 0.10 BRL tolerance
        is_split_payment = payment_count >= 2
        is_reconciled = diff <= 0.10
        is_valid_split_payment = is_split_payment and is_reconciled
        
        return {
            "payment_ids": payment_ids,
            "payment_count": payment_count,
            "item_total_brl": item_total,
            "freight_total_brl": freight_total,
            "payment_total_brl": payment_total,
            "expected_total_brl": expected_total,
            "diff_brl": round(diff, 2),
            "is_split_payment": is_split_payment,
            "is_reconciled": is_reconciled,
            "is_valid_split_payment": is_valid_split_payment
        }
