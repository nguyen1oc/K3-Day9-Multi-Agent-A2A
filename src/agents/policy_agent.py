from typing import Dict, Any, List

class PolicyAgent:
    """
    Policy Engine enforcing EC_POLICY_V1 in strict priority order:
    1. canceled_order_paid
    2. unavailable_order_paid
    3. late_delivery_seller
    4. late_delivery_logistics
    5. valid_split_payment
    6. unsupported_late_claim
    """
    
    def evaluate(
        self,
        order_seller: Dict[str, Any],
        payment: Dict[str, Any],
        delivery: Dict[str, Any]
    ) -> Dict[str, Any]:
        
        is_canceled = order_seller.get("is_canceled", False)
        is_unavailable = order_seller.get("is_unavailable", False)
        payment_total = payment.get("payment_total_brl", 0.0)
        freight_total = payment.get("freight_total_brl", 0.0)
        
        late_due_to_seller = delivery.get("late_due_to_seller", False)
        late_due_to_logistics = delivery.get("late_due_to_logistics", False)
        
        is_valid_split_payment = payment.get("is_valid_split_payment", False)
        
        # Priority Rule 1: canceled_order_paid
        if is_canceled and payment_total > 0:
            primary_issue = "canceled_order_paid"
            cause_code = "ORDER_CANCELED_AFTER_PAYMENT"
            refund_amount = payment_total
            responsible_parties = [{"party_type": "platform", "party_id": "OLIST_PLATFORM"}]
            action = "issue_full_refund"
            case_status = "action_required"

        # Priority Rule 2: unavailable_order_paid
        elif is_unavailable and payment_total > 0:
            primary_issue = "unavailable_order_paid"
            cause_code = "ORDER_UNAVAILABLE_AFTER_PAYMENT"
            refund_amount = payment_total
            responsible_parties = [{"party_type": "platform", "party_id": "OLIST_PLATFORM"}]
            action = "issue_full_refund"
            case_status = "action_required"

        # Priority Rule 3: late_delivery_seller
        elif late_due_to_seller:
            primary_issue = "late_delivery_seller"
            cause_code = "SELLER_HANDOFF_AFTER_LIMIT"
            refund_amount = freight_total
            late_sellers = order_seller.get("late_sellers", [])
            seller_id = late_sellers[0] if late_sellers else (order_seller.get("seller_ids", ["UNKNOWN"])[0] if order_seller.get("seller_ids") else "UNKNOWN")
            responsible_parties = [{"party_type": "seller", "party_id": seller_id}]
            action = "refund_freight"
            case_status = "action_required"

        # Priority Rule 4: late_delivery_logistics
        elif late_due_to_logistics:
            primary_issue = "late_delivery_logistics"
            cause_code = "CARRIER_DELIVERED_AFTER_ESTIMATE"
            refund_amount = freight_total
            responsible_parties = [{"party_type": "logistics_provider", "party_id": "LOGISTICS_PROVIDER"}]
            action = "refund_freight"
            case_status = "action_required"

        # Priority Rule 5: valid_split_payment
        elif is_valid_split_payment:
            primary_issue = "valid_split_payment"
            cause_code = "MULTIPLE_PAYMENTS_RECONCILED"
            refund_amount = 0.0
            responsible_parties = []
            action = "explain_valid_split_payment"
            case_status = "no_action"

        # Priority Rule 6: unsupported_late_claim (Default fallback)
        else:
            primary_issue = "unsupported_late_claim"
            cause_code = "DELIVERY_WITHIN_ESTIMATE"
            refund_amount = 0.0
            responsible_parties = []
            action = "reject_late_refund"
            case_status = "no_action"

        return {
            "primary_issue": primary_issue,
            "case_status": case_status,
            "confidence": 0.95,
            "cause_code": cause_code,
            "responsible_parties": responsible_parties,
            "recommended_refund_brl": round(refund_amount, 2),
            "action": action
        }
