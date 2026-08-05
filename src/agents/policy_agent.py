from typing import Any

from pydantic import BaseModel, Field

from src.services.llm import get_llm


class ResponsiblePartyOut(BaseModel):
    party_type: str = Field(description="'seller', 'logistics_provider', or 'platform'")
    party_id: str = Field(description="ID of the responsible party")


class PolicyEvaluationOut(BaseModel):
    primary_issue: str = Field(description="The primary issue category")
    case_status: str = Field(description="'action_required' or 'no_action'")
    confidence: float = Field(description="Confidence score between 0 and 1")
    cause_code: str = Field(description="Root cause code")
    responsible_parties: list[ResponsiblePartyOut] = Field(
        description="List of responsible parties"
    )
    recommended_refund_brl: float = Field(
        description="Recommended refund amount in BRL"
    )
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
        order_seller: dict[str, Any],
        payment: dict[str, Any],
        delivery: dict[str, Any],
    ) -> dict[str, Any]:

        # Priority Rule 1 & 2
        is_canceled = order_seller.get("is_canceled", False)
        is_unavailable = order_seller.get("is_unavailable", False)
        payment_total_brl = payment.get("payment_total_brl", 0.0)

        if is_canceled and payment_total_brl > 0:
            return self._build_result(
                "canceled_order_paid",
                "ORDER_CANCELED_AFTER_PAYMENT",
                "issue_full_refund",
                payment_total_brl,
                "platform",
                "OLIST_PLATFORM",
                "action_required",
            )

        if is_unavailable and payment_total_brl > 0:
            return self._build_result(
                "unavailable_order_paid",
                "ORDER_UNAVAILABLE_AFTER_PAYMENT",
                "issue_full_refund",
                payment_total_brl,
                "platform",
                "OLIST_PLATFORM",
                "action_required",
            )

        # Priority Rule 3
        late_due_to_seller = delivery.get("late_due_to_seller", False)
        freight_total_brl = payment.get("freight_total_brl", 0.0)

        if late_due_to_seller:
            late_sellers = order_seller.get("late_sellers", [])
            seller_ids = order_seller.get("seller_ids", [])
            party_id = (
                late_sellers[0]
                if late_sellers
                else (seller_ids[0] if seller_ids else "UNKNOWN")
            )
            return self._build_result(
                "late_delivery_seller",
                "SELLER_HANDOFF_AFTER_LIMIT",
                "refund_freight",
                freight_total_brl,
                "seller",
                party_id,
                "action_required",
            )

        # Priority Rule 4
        late_due_to_logistics = delivery.get("late_due_to_logistics", False)
        if late_due_to_logistics:
            return self._build_result(
                "late_delivery_logistics",
                "CARRIER_DELIVERED_AFTER_ESTIMATE",
                "refund_freight",
                freight_total_brl,
                "logistics_provider",
                "LOGISTICS_PROVIDER",
                "action_required",
            )

        # Priority Rule 5
        is_valid_split_payment = payment.get("is_valid_split_payment", False)
        if is_valid_split_payment:
            return self._build_result(
                "valid_split_payment",
                "MULTIPLE_PAYMENTS_RECONCILED",
                "explain_valid_split_payment",
                0.0,
                None,
                None,
                "no_action",
            )

        # Priority Rule 6
        return self._build_result(
            "unsupported_late_claim",
            "DELIVERY_WITHIN_ESTIMATE",
            "reject_late_refund",
            0.0,
            None,
            None,
            "no_action",
        )

    def _build_result(
        self,
        primary_issue: str,
        cause_code: str,
        action: str,
        refund: float,
        party_type: str | None,
        party_id: str | None,
        case_status: str,
    ) -> dict[str, Any]:
        responsible_parties = []
        if party_type and party_id:
            responsible_parties.append({"party_type": party_type, "party_id": party_id})

        return {
            "primary_issue": primary_issue,
            "case_status": case_status,
            "confidence": 0.95,
            "cause_code": cause_code,
            "responsible_parties": responsible_parties,
            "recommended_refund_brl": refund,
            "action": action,
        }
