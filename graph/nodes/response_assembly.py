"""Response assembly node — formats final output into
the shape the API and UI will consume."""

from graph.state import PipelineState


def _build_query_context(extracted_context: dict) -> dict:
    """Pull the fields the UI needs out of the full extracted_context object."""
    return {
        "situation": extracted_context.get("situation"),
        "decision_category": extracted_context.get("decision_category"),
        "stakes": extracted_context.get("stakes"),
        "endeavor_stage": extracted_context.get("endeavor_stage"),
        "geography": extracted_context.get("geography"),
    }


def response_assembly(state: PipelineState) -> dict:
    """
    LangGraph node: assembles final response.

    Reads:  state["perspectives"], state["extracted_context"],
            state["compressed_candidates"], state["low_confidence"],
            state["clarification_needed"], state["clarification_question"]
    Writes: state["response"] as a structured dict (not a string —
            a dict the API will return)
    """
    extracted_context = state.get("extracted_context") or {}
    low_confidence = bool(state.get("low_confidence"))
    clarification_needed = bool(state.get("clarification_needed"))
    domain = state["domain"]

    query_context = _build_query_context(extracted_context)

    if clarification_needed:
        return {
            "response": {
                "perspectives": [],
                "query_context": query_context,
                "low_confidence": low_confidence,
                "clarification_needed": True,
                "clarification_question": state.get("clarification_question"),
                "domain": domain,
                "perspective_count": 0,
            }
        }

    perspectives = state.get("perspectives") or []
    if not perspectives:
        return {"error": "response_assembly failed: no perspectives generated"}

    compressed_candidates = state.get("compressed_candidates") or []
    transferability_by_id = {
        c.get("tuple_id"): c.get("transferability") for c in compressed_candidates
    }

    assembled_perspectives = []
    for perspective in perspectives:
        grounded_in = perspective.get("grounded_in")
        transferability = transferability_by_id.get(grounded_in) or {}
        assembled_perspectives.append(
            {
                "person_id": perspective.get("person_id"),
                "person_name": perspective.get("person_name"),
                "stance": perspective.get("stance"),
                "reasoning": perspective.get("reasoning"),
                "bias_disclosure": perspective.get("bias_disclosure"),
                "transferability_note": perspective.get("transferability_note"),
                "grounded_in": grounded_in,
                "recommendation": perspective.get("recommendation"),
                "transferability": transferability,
            }
        )

    return {
        "response": {
            "perspectives": assembled_perspectives,
            "query_context": query_context,
            "low_confidence": low_confidence,
            "clarification_needed": False,
            "clarification_question": None,
            "domain": domain,
            "perspective_count": len(assembled_perspectives),
        }
    }
