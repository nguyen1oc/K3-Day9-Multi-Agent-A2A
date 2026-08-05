import json
from typing import Dict, Any
from src.data_loader import DataLoader
from src.agents.order_seller_agent import OrderSellerAgent
from src.agents.payment_agent import PaymentAgent
from src.agents.delivery_agent import DeliveryAgent
from src.agents.policy_agent import PolicyAgent
from src.agents.verifier_agent import VerifierAgent
from src.models import CaseInput, CaseOutput
from config import TRACE_FILE_PATH

class CoordinatorAgent:
    """Master Orchestrator Agent for Multi-Agent Dispute Resolution."""

    def __init__(self):
        self.data_loader = DataLoader()
        self.order_seller_agent = OrderSellerAgent()
        self.payment_agent = PaymentAgent()
        self.delivery_agent = DeliveryAgent()
        self.policy_agent = PolicyAgent()
        self.verifier_agent = VerifierAgent()

    def process_case(self, case_input: CaseInput) -> CaseOutput:
        case_id = case_input.case_id
        order_id = case_input.customer_request.claimed_order_id

        # Step 1: Ingest tabular context
        order_context = self.data_loader.get_order_context(order_id)

        # Step 2: Domain Agents Analysis
        order_seller_res = self.order_seller_agent.analyze(order_context)
        payment_res = self.payment_agent.analyze(order_context)
        delivery_res = self.delivery_agent.analyze(order_context, order_seller_res)

        # Step 3: Policy Decision
        policy_res = self.policy_agent.evaluate(order_seller_res, payment_res, delivery_res)

        # Step 4: Verification & Schema Building
        case_output = self.verifier_agent.verify_and_build(
            case_id=case_id,
            order_id=order_id,
            order_seller=order_seller_res,
            payment=payment_res,
            policy_res=policy_res
        )

        # Step 5: Trace Logging
        self._write_trace(case_id, order_id, policy_res)

        return case_output

    def _write_trace(self, case_id: str, order_id: str, policy_res: Dict[str, Any]):
        trace_entry = {
            "case_id": case_id,
            "order_id": order_id,
            "agent_handoffs": [
                "Coordinator -> OrderSellerAgent & PaymentAgent & DeliveryAgent",
                "Domain Agents -> PolicyAgent",
                "PolicyAgent -> VerifierAgent",
                "VerifierAgent -> Coordinator"
            ],
            "primary_issue": policy_res.get("primary_issue"),
            "action": policy_res.get("action")
        }
        with open(TRACE_FILE_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(trace_entry, ensure_ascii=False) + "\n")
