"""Pydantic models for the FastAPI chat endpoint."""

from typing import Optional

from pydantic import BaseModel


class ChatRequest(BaseModel):
    message: str
    domain: str = "founder decisions"
    session_id: Optional[str] = None


class TransferabilityModel(BaseModel):
    similarity_score: float
    differences: list[str]
    recommendation: str
    time_pressure_match: Optional[bool] = None
    reversibility_match: Optional[bool] = None
    authority_match: Optional[bool] = None


class PerspectiveModel(BaseModel):
    person_id: str
    person_name: str
    stance: str
    reasoning: str
    bias_disclosure: str
    transferability_note: str
    grounded_in: str
    recommendation: str
    transferability: Optional[TransferabilityModel] = None


class QueryContextModel(BaseModel):
    situation: Optional[str] = None
    decision_category: Optional[str] = None
    stakes: Optional[str] = None
    endeavor_stage: Optional[str] = None
    geography: Optional[str] = None


class ChatResponse(BaseModel):
    perspectives: list[PerspectiveModel] = []
    query_context: Optional[QueryContextModel] = None
    low_confidence: bool = False
    clarification_needed: bool = False
    clarification_question: Optional[str] = None
    domain: str = "founder decisions"
    perspective_count: int = 0
    error: Optional[str] = None
