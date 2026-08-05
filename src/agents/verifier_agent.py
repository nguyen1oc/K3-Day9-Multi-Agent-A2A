from typing import Any

from src.models import (
    AffectedEntities,
    Assessment,
    CaseOutput,
    FinancialResolution,
    RankedCause,
    ResponsibleParty,
    RootCauseAnalysis,
)


class VerifierAgent:
    """
    Verifier Agent ensuring evidence IDs, entity constraints, float rounding,
    and output schema compliance before writing final JSON.
    """

    def verify_and_build(
        self,
        case_id: str,
        order_id: str,
        order_seller: dict[str, Any],
        payment: dict[str, Any],
        policy_res: dict[str, Any],
    ) -> CaseOutput:

        item_ids = order_seller.get("item_ids", [])[:5]
        seller_ids = order_seller.get("seller_ids", [])[:5]
        payment_ids = payment.get("payment_ids", [])[:5]
        order_ids = [order_id][:5]

        # Financials
        item_total = payment.get("item_total_brl", 0.0) if item_ids else 0.0
        freight_total = payment.get("freight_total_brl", 0.0) if item_ids else 0.0
        payment_total = payment.get("payment_total_brl", 0.0)
        rec_refund = policy_res.get("recommended_refund_brl", 0.0)

        financial_resolution = FinancialResolution(
            currency="BRL",
            item_total_brl=round(item_total, 2),
            freight_total_brl=round(freight_total, 2),
            payment_total_brl=round(payment_total, 2),
            recommended_refund_brl=round(rec_refund, 2),
        )

        # Build Evidence IDs
        evidence_ids: list[str] = []
        evidence_ids.append(f"order:{order_id}")

        for i_id in item_ids:
            evidence_ids.append(f"item:{i_id}")

        for p_id in payment_ids:
            evidence_ids.append(f"payment:{p_id}")

        for s_id in seller_ids:
            evidence_ids.append(f"seller:{s_id}")

        cause_code = policy_res.get("cause_code", "")
        if cause_code:
            evidence_ids.append(f"policy:{cause_code}")

        # Limit to max 10 evidence IDs
        evidence_ids = evidence_ids[:10]

        # Assessment
        assessment = Assessment(
            primary_issue=policy_res.get("primary_issue", "unsupported_late_claim"),
            case_status=policy_res.get("case_status", "no_action"),
            confidence=round(float(policy_res.get("confidence", 0.95)), 2),
        )

        # Affected Entities
        affected_entities = AffectedEntities(
            order_ids=order_ids,
            item_ids=item_ids,
            seller_ids=seller_ids,
            payment_ids=payment_ids,
        )

        # Root cause analysis
        ranked_causes = [RankedCause(cause_code=cause_code, rank=1)][:3]
        resp_parties = [
            ResponsibleParty(party_type=rp["party_type"], party_id=rp["party_id"])
            for rp in policy_res.get("responsible_parties", [])
        ][:3]

        root_cause_analysis = RootCauseAnalysis(
            ranked_causes=ranked_causes, responsible_parties=resp_parties
        )

        actions = [policy_res.get("action", "reject_late_refund")][:5]

        return CaseOutput(
            case_id=case_id,
            assessment=assessment,
            affected_entities=affected_entities,
            root_cause_analysis=root_cause_analysis,
            evidence_ids=evidence_ids,
            financial_resolution=financial_resolution,
            resolution_actions=actions,
        )
