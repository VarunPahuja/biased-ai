"""Rerank and compress node — sorts by transferability score,
selects top candidates, compresses each to ~100 tokens."""

import json
from pathlib import Path

from graph.state import PipelineState

TUPLES_PATH = Path(__file__).resolve().parent.parent.parent / "extraction" / "extracted" / "tuples.json"
TUPLE_LOOKUP: dict = {t["tuple_id"]: t for t in json.loads(TUPLES_PATH.read_text(encoding="utf-8"))}

TOP_N = 6
LOW_CONFIDENCE_THRESHOLD = 0.4
QUALIFYING_RECOMMENDATIONS = {"apply_directly", "apply_with_caution"}

SITUATION_MAX_CHARS = 100
REASONING_MAX_CHARS = 150
OUTCOME_MAX_CHARS = 100
HINDSIGHT_MAX_CHARS = 80


def _truncate_words(text: str, max_chars: int) -> str:
    """Truncate text to at most max_chars, breaking on whole words only."""
    if not text:
        return ""
    if len(text) <= max_chars:
        return text

    words = text.split(" ")
    result = ""
    for word in words:
        candidate = f"{result} {word}".strip()
        if len(candidate) > max_chars:
            break
        result = candidate
    return result


def _select_top_candidates(scored_candidates: list[dict], top_n: int = TOP_N) -> list[dict]:
    """Sort by transferability similarity_score descending, take top_n, and
    guarantee at least one apply_directly/apply_with_caution candidate is
    present by swapping in the best qualifying candidate from the remainder
    if the initial top_n came back all low_relevance."""
    sorted_candidates = sorted(
        scored_candidates,
        key=lambda c: c["transferability"]["similarity_score"],
        reverse=True,
    )
    top = sorted_candidates[:top_n]
    rest = sorted_candidates[top_n:]

    has_qualifying = any(
        c["transferability"]["recommendation"] in QUALIFYING_RECOMMENDATIONS for c in top
    )
    if not has_qualifying:
        qualifying_rest = [
            c for c in rest if c["transferability"]["recommendation"] in QUALIFYING_RECOMMENDATIONS
        ]
        if qualifying_rest and top:
            top[-1] = qualifying_rest[0]

    return top


def _compress_candidate(candidate: dict) -> dict:
    """Build a compressed ~100-token summary for one scored candidate.

    Pure string construction, no LLM call. situation, decision_made,
    reasoning, outcome, and hindsight are not present on the candidate
    itself (see transferability.py) and are pulled from
    extraction/extracted/tuples.json, keyed by tuple_id.
    """
    tuple_id = candidate.get("tuple_id")
    full = TUPLE_LOOKUP.get(tuple_id, {})
    metadata = candidate.get("metadata", {}) or {}

    person_id = metadata.get("person_id", full.get("person_id", ""))
    situation = full.get("situation", "")
    decision_made = full.get("decision_made", "")
    reasoning = full.get("reasoning", "")
    outcome = full.get("outcome", "")
    hindsight = full.get("hindsight", "")

    compressed_summary = (
        f"{person_id}: {decision_made}. "
        f"Situation: {_truncate_words(situation, SITUATION_MAX_CHARS)}. "
        f"Reasoning: {_truncate_words(reasoning, REASONING_MAX_CHARS)}. "
        f"Outcome: {_truncate_words(outcome, OUTCOME_MAX_CHARS)}. "
        f"Hindsight: {_truncate_words(hindsight, HINDSIGHT_MAX_CHARS)}."
    )

    return {
        "tuple_id": tuple_id,
        "person_id": person_id,
        "compressed_summary": compressed_summary,
        "transferability": candidate["transferability"],
        "original_situation": situation,
        "original_reasoning": reasoning,
    }


def rerank_compress(state: PipelineState) -> dict:
    """
    LangGraph node: ranks scored candidates and compresses top 5-6.

    Reads:  state["scored_candidates"]
    Writes: state["compressed_candidates"], state["low_confidence"]
            (True if the best similarity_score across all scored
            candidates is below LOW_CONFIDENCE_THRESHOLD)
    """
    scored_candidates = state.get("scored_candidates") or []

    if not scored_candidates:
        return {"compressed_candidates": [], "low_confidence": True}

    best_score = max(c["transferability"]["similarity_score"] for c in scored_candidates)
    low_confidence = best_score < LOW_CONFIDENCE_THRESHOLD

    top_candidates = _select_top_candidates(scored_candidates)
    compressed_candidates = [_compress_candidate(c) for c in top_candidates]

    return {"compressed_candidates": compressed_candidates, "low_confidence": low_confidence}
