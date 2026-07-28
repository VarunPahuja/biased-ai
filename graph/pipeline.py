"""LangGraph pipeline — assembles all nodes into the
full graph with conditional edges."""

from langgraph.graph import END, StateGraph

from db.constants import DEFAULT_DOMAIN
from graph.nodes.clarification import clarification
from graph.nodes.context_extraction import context_extraction
from graph.nodes.perspective_engine import perspective_engine
from graph.nodes.rerank_compress import rerank_compress
from graph.nodes.response_assembly import response_assembly
from graph.nodes.transferability import transferability_scoring
from graph.nodes.triple_retrieval import triple_retrieval
from graph.state import PipelineState

graph = StateGraph(PipelineState)

graph.add_node("context_extraction", context_extraction)
graph.add_node("triple_retrieval", triple_retrieval)
graph.add_node("transferability_scoring", transferability_scoring)
graph.add_node("rerank_compress", rerank_compress)
graph.add_node("perspective_engine", perspective_engine)
graph.add_node("clarification", clarification)
graph.add_node("response_assembly", response_assembly)

graph.set_entry_point("context_extraction")

graph.add_edge("context_extraction", "triple_retrieval")
graph.add_edge("triple_retrieval", "transferability_scoring")
graph.add_edge("transferability_scoring", "rerank_compress")


def route_after_rerank(state: PipelineState) -> str:
    """Conditional edge: low confidence or an already-flagged vague
    query routes to clarification instead of generating perspectives."""
    if state.get("low_confidence") or state.get("clarification_needed"):
        return "clarification"
    return "perspective_engine"


graph.add_conditional_edges(
    "rerank_compress",
    route_after_rerank,
    {
        "clarification": "clarification",
        "perspective_engine": "perspective_engine",
    },
)

graph.add_edge("clarification", "response_assembly")
graph.add_edge("perspective_engine", "response_assembly")
graph.add_edge("response_assembly", END)

pipeline = graph.compile()


def run_pipeline(user_message: str, domain: str = DEFAULT_DOMAIN) -> dict:
    """
    Run the full pipeline from user message to response.

    Returns the final assembled response dict (state["response"]).
    """
    initial_state: PipelineState = {
        "user_message": user_message,
        "domain": domain,
        "extracted_context": None,
        "retrieved_candidates": None,
        "scored_candidates": None,
        "compressed_candidates": None,
        "perspectives": None,
        "response": None,
        "low_confidence": False,
        "clarification_needed": False,
        "clarification_question": None,
        "error": None,
    }
    final_state = pipeline.invoke(initial_state)
    return final_state.get("response") or {}
