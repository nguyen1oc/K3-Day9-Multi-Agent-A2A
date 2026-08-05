import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
import json
from src.models import CaseInput, CustomerRequest
from src.data_loader import DataLoader
from src.agents.order_seller_agent import OrderSellerAgent
from src.agents.payment_agent import PaymentAgent
from src.agents.delivery_agent import DeliveryAgent
from src.agents.policy_agent import PolicyAgent, PolicyEvaluationOut, ResponsiblePartyOut
from src.agents.verifier_agent import VerifierAgent
from src.agents.coordinator_agent import CoordinatorAgent

def get_fake_llm_mock(primary_issue, cause_code, action, refund_amount, case_status, parties):
    mock_llm = MagicMock()
    mock_structured = MagicMock()
    
    out = PolicyEvaluationOut(
        primary_issue=primary_issue,
        case_status=case_status,
        confidence=0.95,
        cause_code=cause_code,
        responsible_parties=[ResponsiblePartyOut(**p) for p in parties],
        recommended_refund_brl=refund_amount,
        action=action
    )
    
    mock_structured.invoke.return_value = out
    mock_llm.with_structured_output.return_value = mock_structured
    return mock_llm

def test_data_loader_initialization():
    loader = DataLoader()
    assert loader.orders_df is not None
    assert not loader.orders_df.empty

@patch('src.agents.policy_agent.get_llm')
def test_policy_agent_canceled_order(mock_get_llm):
    mock_get_llm.return_value = get_fake_llm_mock(
        "canceled_order_paid", "ORDER_CANCELED_AFTER_PAYMENT", "issue_full_refund", 150.0, "action_required",
        [{"party_type": "platform", "party_id": "OLIST_PLATFORM"}]
    )
    
    policy = PolicyAgent()
    order_seller = {"is_canceled": True, "is_unavailable": False}
    payment = {"payment_total_brl": 150.0, "freight_total_brl": 20.0}
    delivery = {"late_due_to_seller": False, "late_due_to_logistics": False}

    res = policy.evaluate(order_seller, payment, delivery)
    assert res["primary_issue"] == "canceled_order_paid"
    assert res["recommended_refund_brl"] == 150.0
    assert res["case_status"] == "action_required"
    assert res["action"] == "issue_full_refund"

@patch('src.agents.policy_agent.get_llm')
def test_policy_agent_late_delivery_seller(mock_get_llm):
    mock_get_llm.return_value = get_fake_llm_mock(
        "late_delivery_seller", "SELLER_HANDOFF_AFTER_LIMIT", "refund_freight", 25.0, "action_required",
        [{"party_type": "seller", "party_id": "seller_123"}]
    )
    
    policy = PolicyAgent()
    order_seller = {"is_canceled": False, "is_unavailable": False, "seller_ids": ["seller_123"], "late_sellers": ["seller_123"]}
    payment = {"payment_total_brl": 150.0, "freight_total_brl": 25.0}
    delivery = {"late_due_to_seller": True, "late_due_to_logistics": False}

    res = policy.evaluate(order_seller, payment, delivery)
    assert res["primary_issue"] == "late_delivery_seller"
    assert res["recommended_refund_brl"] == 25.0
    assert res["case_status"] == "action_required"
    assert res["action"] == "refund_freight"

def test_verifier_agent_evidence_formatting():
    verifier = VerifierAgent()
    order_seller = {"item_ids": ["ord1:1"], "seller_ids": ["s1"]}
    payment = {"payment_ids": ["ord1:1"], "item_total_brl": 100.0, "freight_total_brl": 15.0, "payment_total_brl": 115.0}
    policy_res = {
        "primary_issue": "late_delivery_seller",
        "case_status": "action_required",
        "confidence": 0.95,
        "cause_code": "SELLER_HANDOFF_AFTER_LIMIT",
        "responsible_parties": [{"party_type": "seller", "party_id": "s1"}],
        "recommended_refund_brl": 15.0,
        "action": "refund_freight"
    }

    output = verifier.verify_and_build("EC_999", "ord1", order_seller, payment, policy_res)
    assert output.case_id == "EC_999"
    assert "order:ord1" in output.evidence_ids
    assert "item:ord1:1" in output.evidence_ids
    assert "payment:ord1:1" in output.evidence_ids
    assert "seller:s1" in output.evidence_ids
    assert "policy:SELLER_HANDOFF_AFTER_LIMIT" in output.evidence_ids
    assert output.financial_resolution.recommended_refund_brl == 15.0

def test_coordinator_agent_end_to_end():
    from src.agents.graph import policy_agent
    original_llm = policy_agent.llm
    
    mock_llm = MagicMock()
    mock_structured = MagicMock()
    out = PolicyEvaluationOut(
        primary_issue="late_delivery_seller",
        case_status="action_required",
        confidence=0.95,
        cause_code="SELLER_HANDOFF_AFTER_LIMIT",
        responsible_parties=[ResponsiblePartyOut(party_type="seller", party_id="seller_123")],
        recommended_refund_brl=25.0,
        action="refund_freight"
    )
    mock_structured.invoke.return_value = out
    mock_llm.invoke = mock_structured.invoke # Because with_structured_output is already called and stored in self.llm
    # Wait, policy_agent.llm is the result of with_structured_output, so its invoke() returns PolicyEvaluationOut directly.
    mock_structured_llm = MagicMock()
    mock_structured_llm.invoke.return_value = out
    policy_agent.llm = mock_structured_llm
    
    try:
        loader = DataLoader()
        sample_order_id = str(loader.orders_df.iloc[0]["order_id"])

        case_input = CaseInput(
            case_id="EC_TEST_001",
            opened_at="2018-10-18T00:00:00-03:00",
            customer_request=CustomerRequest(
                language="vi",
                message="Test case dispute request",
                claimed_order_id=sample_order_id
            ),
            policy_version="EC_POLICY_V1"
        )

        coordinator = CoordinatorAgent()
        output = coordinator.process_case(case_input)

        assert output.case_id == "EC_TEST_001"
        assert output.assessment.confidence >= 0.0 and output.assessment.confidence <= 1.0
        assert len(output.evidence_ids) <= 10
    finally:
        policy_agent.llm = original_llm
