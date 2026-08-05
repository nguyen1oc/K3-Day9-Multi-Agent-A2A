import time
from typing import Dict, Any, List
from data_loader import DataLoader
from models import MODEL_NAME
from .order_seller_agent import OrderSellerAgent
from .delivery_agent import DeliveryAgent
from .payment_agent import PaymentAgent
from .policy_agent import PolicyAgent
from .verifier_agent import VerifierAgent
from .llm_verifier_agent import LLMVerifierAgent

class CoordinatorAgent:
    def __init__(self, data_loader: DataLoader):
        self.data_loader = data_loader
        self.order_seller_agent = OrderSellerAgent()
        self.delivery_agent = DeliveryAgent()
        self.payment_agent = PaymentAgent()
        self.policy_agent = PolicyAgent()
        self.llm_verifier_agent = LLMVerifierAgent()
        self.verifier_agent = VerifierAgent()

    def process_case(self, case_input: Dict[str, Any]) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
        case_id = case_input["case_id"]
        customer_req = case_input.get("customer_request", {})
        claimed_order_id = customer_req.get("claimed_order_id")
        
        traces = []
        
        # Handoff 1: Load Data
        order_data = self.data_loader.get_order_details(claimed_order_id)
        if not order_data:
            raise ValueError(f"Order ID {claimed_order_id} not found in dataset!")

        traces.append({
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "case_id": case_id,
            "agent": "CoordinatorAgent",
            "action": "LOAD_DATA",
            "payload": {"claimed_order_id": claimed_order_id, "found": True}
        })

        # Agent Handoff 2: Order & Seller Analysis
        order_info = self.order_seller_agent.process(order_data)
        traces.append({
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "case_id": case_id,
            "agent": "OrderSellerAgent",
            "action": "ANALYZE_ORDER_SELLER",
            "payload": order_info
        })

        # Agent Handoff 3: Delivery Analysis
        delivery_info = self.delivery_agent.process(order_data)
        traces.append({
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "case_id": case_id,
            "agent": "DeliveryAgent",
            "action": "ANALYZE_DELIVERY",
            "payload": delivery_info
        })

        # Agent Handoff 4: Payment Analysis
        payment_info = self.payment_agent.process(order_data)
        traces.append({
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "case_id": case_id,
            "agent": "PaymentAgent",
            "action": "ANALYZE_PAYMENT",
            "payload": payment_info
        })

        # Agent Handoff 5: Policy Resolution
        policy_result = self.policy_agent.process(order_info, delivery_info, payment_info)
        traces.append({
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "case_id": case_id,
            "agent": "PolicyAgent",
            "action": "EVALUATE_POLICY",
            "payload": policy_result
        })

        # LLM Verification
        llm_verification = self.llm_verifier_agent.verify(
            case_input, order_info, delivery_info, payment_info, policy_result
        )
        traces.append({
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "case_id": case_id,
            "agent": "LLMVerifierAgent",
            "action": "VERIFY_POLICY_WITH_LLM",
            "payload": {
                "model": MODEL_NAME,
                **llm_verification,
            }
        })
        
        confidence = 1.0

        # Agent Handoff 6: Verification & Final JSON Assembly
        final_output = self.verifier_agent.build_output(case_id, order_data, policy_result, confidence=confidence)
        traces.append({
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "case_id": case_id,
            "agent": "VerifierAgent",
            "action": "VERIFY_AND_ASSEMBLE",
            "payload": {"primary_issue": final_output["assessment"]["primary_issue"], "status": final_output["assessment"]["case_status"]}
        })

        return final_output, traces
