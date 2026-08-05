from typing import Dict, Any, List
from pydantic import BaseModel, Field
import json
from src.services.llm import get_llm

class ResponsiblePartyOut(BaseModel):
    party_type: str = Field(description="'seller', 'logistics_provider', or 'platform'")
    party_id: str = Field(description="ID of the responsible party")

class PolicyEvaluationOut(BaseModel):
    primary_issue: str = Field(description="The primary issue category")
    case_status: str = Field(description="'action_required' or 'no_action'")
    confidence: float = Field(description="Confidence score between 0 and 1")
    cause_code: str = Field(description="Root cause code")
    responsible_parties: List[ResponsiblePartyOut] = Field(description="List of responsible parties")
    recommended_refund_brl: float = Field(description="Recommended refund amount in BRL")
    action: str = Field(description="Action to take")

class PolicyAgent:
    """
    Policy Engine enforcing EC_POLICY_V1 in strict priority order via LLM:
    1. canceled_order_paid
    2. unavailable_order_paid
    3. late_delivery_seller
    4. late_delivery_logistics
    5. valid_split_payment
    6. unsupported_late_claim
    """
    
    def __init__(self):
        self.llm = get_llm().with_structured_output(PolicyEvaluationOut)
    
    def evaluate(
        self,
        order_seller: Dict[str, Any],
        payment: Dict[str, Any],
        delivery: Dict[str, Any]
    ) -> Dict[str, Any]:
        
        prompt = f"""
You are an expert E-commerce Dispute Resolution agent enforcing EC_POLICY_V1 rules.
Given the following context from domain agents, evaluate the case strictly according to these priorities:

Priority Rule 1: canceled_order_paid
Condition: is_canceled == true AND payment_total_brl > 0
Result: primary_issue="canceled_order_paid", cause_code="ORDER_CANCELED_AFTER_PAYMENT", action="issue_full_refund", refund=payment_total_brl, party_type="platform", party_id="OLIST_PLATFORM", case_status="action_required"

Priority Rule 2: unavailable_order_paid
Condition: is_unavailable == true AND payment_total_brl > 0
Result: primary_issue="unavailable_order_paid", cause_code="ORDER_UNAVAILABLE_AFTER_PAYMENT", action="issue_full_refund", refund=payment_total_brl, party_type="platform", party_id="OLIST_PLATFORM", case_status="action_required"

Priority Rule 3: late_delivery_seller
Condition: late_due_to_seller == true
Result: primary_issue="late_delivery_seller", cause_code="SELLER_HANDOFF_AFTER_LIMIT", action="refund_freight", refund=freight_total_brl, party_type="seller", party_id=late_sellers[0] (or seller_ids[0] if empty, or "UNKNOWN"), case_status="action_required"

Priority Rule 4: late_delivery_logistics
Condition: late_due_to_logistics == true
Result: primary_issue="late_delivery_logistics", cause_code="CARRIER_DELIVERED_AFTER_ESTIMATE", action="refund_freight", refund=freight_total_brl, party_type="logistics_provider", party_id="LOGISTICS_PROVIDER", case_status="action_required"

Priority Rule 5: valid_split_payment
Condition: is_valid_split_payment == true
Result: primary_issue="valid_split_payment", cause_code="MULTIPLE_PAYMENTS_RECONCILED", action="explain_valid_split_payment", refund=0.0, party_type=none, case_status="no_action"

Priority Rule 6: unsupported_late_claim (Default fallback)
Condition: Any other case
Result: primary_issue="unsupported_late_claim", cause_code="DELIVERY_WITHIN_ESTIMATE", action="reject_late_refund", refund=0.0, party_type=none, case_status="no_action"

---
Context from Domain Agents:
Order Seller Res: {json.dumps(order_seller)}
Payment Res: {json.dumps(payment)}
Delivery Res: {json.dumps(delivery)}

Provide the structured evaluation output based strictly on these rules. Set confidence to 0.95.
"""
        result: PolicyEvaluationOut = self.llm.invoke(prompt)
        
        return {
            "primary_issue": result.primary_issue,
            "case_status": result.case_status,
            "confidence": result.confidence,
            "cause_code": result.cause_code,
            "responsible_parties": [
                {"party_type": p.party_type, "party_id": p.party_id}
                for p in result.responsible_parties
            ],
            "recommended_refund_brl": result.recommended_refund_brl,
            "action": result.action
        }
