import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
import json
from src.models import CaseInput, CustomerRequest
from src.data_loader import DataLoader
from src.agents.order_seller_agent import OrderSellerAgent
from src.agents.payment_agent import PaymentAgent
from src.agents.delivery_agent import DeliveryAgent
from src.agents.policy_agent import PolicyAgent
from src.agents.verifier_agent import VerifierAgent
from src.agents.coordinator_agent import CoordinatorAgent

def test_data_loader_initialization():
    loader = DataLoader()
    assert loader.orders_df is not None
    assert not loader.orders_df.empty

def test_policy_agent_canceled_order():
    policy = PolicyAgent()
    order_seller = {"is_canceled": True, "is_unavailable": False}
    payment = {"payment_total_brl": 150.0, "freight_total_brl": 20.0}
    delivery = {"late_due_to_seller": False, "late_due_to_logistics": False}

    res = policy.evaluate(order_seller, payment, delivery)
    assert res["primary_issue"] == "canceled_order_paid"
    assert res["recommended_refund_brl"] == 150.0
    assert res["case_status"] == "action_required"
    assert res["action"] == "issue_full_refund"

def test_policy_agent_late_delivery_seller():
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
