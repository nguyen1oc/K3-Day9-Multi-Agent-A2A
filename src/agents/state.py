from typing import Any, TypedDict

from src.models import CaseInput, CaseOutput


class AgentState(TypedDict, total=False):
    """
    State for the multi-agent dispute resolution pipeline.
    """

    case_input: CaseInput
    order_context: dict[str, Any] | None
    order_seller_res: dict[str, Any] | None
    payment_res: dict[str, Any] | None
    delivery_res: dict[str, Any] | None
    policy_res: dict[str, Any] | None
    case_output: CaseOutput | None
    error: str | None
