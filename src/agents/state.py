from typing import Dict, Any, Optional, TypedDict
from src.models import CaseInput, CaseOutput

class AgentState(TypedDict, total=False):
    """
    State for the multi-agent dispute resolution pipeline.
    """
    case_input: CaseInput
    order_context: Optional[Dict[str, Any]]
    order_seller_res: Optional[Dict[str, Any]]
    payment_res: Optional[Dict[str, Any]]
    delivery_res: Optional[Dict[str, Any]]
    policy_res: Optional[Dict[str, Any]]
    case_output: Optional[CaseOutput]
    error: Optional[str]
