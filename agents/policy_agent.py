from typing import Dict, Any

class PolicyAgent:
    def process(self, order_info: Dict[str, Any], delivery_info: Dict[str, Any], payment_info: Dict[str, Any]) -> Dict[str, Any]:
        order_status = order_info.get("order_status")
        payment_total = payment_info.get("payment_total_brl", 0.0)
        freight_total = payment_info.get("freight_total_brl", 0.0)
        
        delivered_late = delivery_info.get("delivered_late", False)
        seller_handoff_late = order_info.get("seller_handoff_late", False)
        payment_count = payment_info.get("payment_count", 0)
        reconciled = payment_info.get("reconciled", True)

        # 1. Canceled order paid
        if order_status == "canceled" and payment_total > 0:
            return {
                "primary_issue": "canceled_order_paid",
                "cause_code": "ORDER_CANCELED_AFTER_PAYMENT",
                "responsible_party_type": "platform",
                "responsible_party_id": "OLIST_PLATFORM",
                "recommended_refund": payment_total,
                "action": "issue_full_refund",
                "case_status": "action_required"
            }

        # 2. Unavailable order paid
        if order_status == "unavailable" and payment_total > 0:
            return {
                "primary_issue": "unavailable_order_paid",
                "cause_code": "ORDER_UNAVAILABLE_AFTER_PAYMENT",
                "responsible_party_type": "platform",
                "responsible_party_id": "OLIST_PLATFORM",
                "recommended_refund": payment_total,
                "action": "issue_full_refund",
                "case_status": "action_required"
            }

        # 3. Late delivery by seller
        if delivered_late and seller_handoff_late:
            late_sellers = order_info.get("late_sellers", [])
            seller_id = late_sellers[0] if late_sellers else (order_info.get("all_sellers", ["UNKNOWN"])[0] if order_info.get("all_sellers") else "UNKNOWN")
            return {
                "primary_issue": "late_delivery_seller",
                "cause_code": "SELLER_HANDOFF_AFTER_LIMIT",
                "responsible_party_type": "seller",
                "responsible_party_id": seller_id,
                "recommended_refund": freight_total,
                "action": "refund_freight",
                "case_status": "action_required"
            }

        # 4. Late delivery by logistics
        if delivered_late and not seller_handoff_late:
            return {
                "primary_issue": "late_delivery_logistics",
                "cause_code": "CARRIER_DELIVERED_AFTER_ESTIMATE",
                "responsible_party_type": "logistics_provider",
                "responsible_party_id": "LOGISTICS_PROVIDER",
                "recommended_refund": freight_total,
                "action": "refund_freight",
                "case_status": "action_required"
            }

        # 5. Valid split payment
        if payment_count >= 2 and reconciled:
            return {
                "primary_issue": "valid_split_payment",
                "cause_code": "MULTIPLE_PAYMENTS_RECONCILED",
                "responsible_party_type": None,
                "responsible_party_id": None,
                "recommended_refund": 0.0,
                "action": "explain_valid_split_payment",
                "case_status": "no_action"
            }

        # 6. Unsupported late claim / Default
        return {
            "primary_issue": "unsupported_late_claim",
            "cause_code": "DELIVERY_WITHIN_ESTIMATE",
            "responsible_party_type": None,
            "responsible_party_id": None,
            "recommended_refund": 0.0,
            "action": "reject_late_refund",
            "case_status": "no_action"
        }
