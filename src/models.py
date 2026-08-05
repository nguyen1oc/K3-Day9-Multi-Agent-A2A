from typing import List, Optional
from pydantic import BaseModel, Field

# --- INPUT SCHEMAS ---

class CustomerRequest(BaseModel):
    language: str
    message: str
    claimed_order_id: str

class CaseInput(BaseModel):
    case_id: str
    opened_at: str
    customer_request: CustomerRequest
    policy_version: str = "EC_POLICY_V1"


# --- OUTPUT SCHEMAS ---

class Assessment(BaseModel):
    primary_issue: str
    case_status: str  # "action_required" or "no_action"
    confidence: float = Field(ge=0.0, le=1.0)

class AffectedEntities(BaseModel):
    order_ids: List[str] = Field(default_factory=list)
    item_ids: List[str] = Field(default_factory=list)
    seller_ids: List[str] = Field(default_factory=list)
    payment_ids: List[str] = Field(default_factory=list)

class RankedCause(BaseModel):
    cause_code: str
    rank: int = 1

class ResponsibleParty(BaseModel):
    party_type: str  # "seller", "logistics_provider", or "platform"
    party_id: str    # seller_id or "LOGISTICS_PROVIDER" or "OLIST_PLATFORM"

class RootCauseAnalysis(BaseModel):
    ranked_causes: List[RankedCause] = Field(default_factory=list)
    responsible_parties: List[ResponsibleParty] = Field(default_factory=list)

class FinancialResolution(BaseModel):
    currency: str = "BRL"
    item_total_brl: float
    freight_total_brl: float
    payment_total_brl: float
    recommended_refund_brl: float

class CaseOutput(BaseModel):
    case_id: str
    assessment: Assessment
    affected_entities: AffectedEntities
    root_cause_analysis: RootCauseAnalysis
    evidence_ids: List[str] = Field(default_factory=list)
    financial_resolution: FinancialResolution
    resolution_actions: List[str] = Field(default_factory=list)
