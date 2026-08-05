import json
from typing import Dict, Any
from src.models import CaseInput, CaseOutput
from src.agents.graph import graph
from config import TRACE_FILE_PATH

class CoordinatorAgent:
    """Master Orchestrator Agent for Multi-Agent Dispute Resolution."""

    def __init__(self):
        pass

    def process_case(self, case_input: CaseInput) -> CaseOutput:
        case_id = case_input.case_id
        order_id = case_input.customer_request.claimed_order_id

        # Invoke the LangGraph pipeline
        initial_state = {"case_input": case_input}
        final_state = graph.invoke(initial_state)

        policy_res = final_state["policy_res"]
        case_output = final_state["case_output"]

        # Trace Logging
        self._write_trace(case_id, order_id, policy_res)

        return case_output

    def _write_trace(self, case_id: str, order_id: str, policy_res: Dict[str, Any]):
        trace_entry = {
            "case_id": case_id,
            "order_id": order_id,
            "agent_handoffs": [
                "Coordinator -> LangGraph Pipeline",
                "load_data -> analyze_order_seller -> analyze_payment -> analyze_delivery",
                "Domain Agents -> evaluate_policy",
                "evaluate_policy -> verify_and_build"
            ],
            "primary_issue": policy_res.get("primary_issue"),
            "action": policy_res.get("action")
        }
        with open(TRACE_FILE_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(trace_entry, ensure_ascii=False) + "\n")
