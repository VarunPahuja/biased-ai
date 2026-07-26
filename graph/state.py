"""Shared LangGraph state schema for the experience retrieval pipeline."""

from typing import Optional, TypedDict


class PipelineState(TypedDict):
    """Shared state passed between all nodes in the LangGraph pipeline."""

    # User input
    user_message: str

    # Extracted context (populated by context_extraction node)
    extracted_context: Optional[dict]
    # Will contain: situation, decision_category, stakes,
    # endeavor_stage, geography, constraints, domain

    # Retrieval results (populated by triple_retrieval node)
    retrieved_candidates: Optional[list[dict]]
    # Each candidate: tuple data + retrieval_strategy field
    # indicating which strategy surfaced it

    # Scored candidates (populated by transferability node)
    scored_candidates: Optional[list[dict]]

    # Compressed candidates (populated by rerank_compress node)
    compressed_candidates: Optional[list[dict]]

    # Generated perspectives (populated by perspective_engine)
    perspectives: Optional[list[dict]]

    # Final assembled response
    response: Optional[str]

    # Pipeline metadata
    domain: str
    low_confidence: bool
    clarification_needed: bool
    clarification_question: Optional[str]
    error: Optional[str]
