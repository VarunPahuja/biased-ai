"""
Stage 5 automated test suite.

Runs a real user message through context_extraction -> triple_retrieval
(Stage 4) -> transferability_scoring -> rerank_compress and checks the
output at each step. Assumes db/seed.py has already been run successfully
(Stage 3) and GOOGLE_API_KEY is set in .env — this exercises real Gemini
calls, not mocks.

Run with: uv run eval/test_stage_5.py
"""

import sys

sys.path.insert(0, ".")

from db.constants import DEFAULT_DOMAIN
from graph.nodes.context_extraction import (
    REQUIRED_FIELDS,
    VALID_DECISION_CATEGORIES,
    VALID_STAKES,
    context_extraction,
)
from graph.nodes.rerank_compress import rerank_compress
from graph.nodes.transferability import VALID_RECOMMENDATIONS, transferability_scoring
from graph.nodes.triple_retrieval import triple_retrieval

USER_MESSAGE = (
    "I'm a solo founder in India. I've been bootstrapping for 18 months and "
    "just reached $2k MRR. A VC firm reached out offering $500k seed. I'm "
    "not sure whether to take it or keep going alone."
)

MIN_COMPRESSED_CANDIDATES = 1
MAX_COMPRESSED_CANDIDATES = 6

required_failures = 0


def record(name: str, passed: bool, reason: str = "") -> bool:
    global required_failures
    status = "PASS" if passed else "FAIL"
    line = f"[{status}] {name}"
    if not passed and reason:
        line += f" - {reason}"
    print(line)
    if not passed:
        required_failures += 1
    return passed


def build_state() -> dict:
    """Build a PipelineState-shaped dict with only user_message and domain set."""
    return {
        "user_message": USER_MESSAGE,
        "extracted_context": None,
        "retrieved_candidates": None,
        "scored_candidates": None,
        "compressed_candidates": None,
        "perspectives": None,
        "response": None,
        "domain": DEFAULT_DOMAIN,
        "low_confidence": False,
        "clarification_needed": False,
        "clarification_question": None,
        "error": None,
    }


def run_node(state: dict, fn, test_name: str) -> tuple[dict, dict, bool]:
    """Call a node function, merge its return dict into state, and record a
    PASS/FAIL for whether the call raised or the node reported an error."""
    try:
        result = fn(state)
    except Exception as exc:
        passed = record(test_name, False, f"raised {type(exc).__name__}: {exc}")
        return state, {}, passed

    error = result.get("error")
    passed = record(test_name, error is None, f"result contained error: {error}" if error else "")
    state.update(result)
    return state, result, passed


def call_node_silently(state: dict, fn) -> dict:
    """Call an intermediate node (not one of the 14 graded tests) and merge
    its result into state. Failures surface downstream as empty candidate
    lists, which the graded tests already check — this does not affect the
    pass/fail count or exit code on its own."""
    try:
        result = fn(state)
    except Exception as exc:
        print(f"-- {fn.__name__} raised {type(exc).__name__}: {exc} --")
        return state

    if result.get("error"):
        print(f"-- {fn.__name__} reported error: {result['error']} --")
    state.update(result)
    return state


def test_extracted_context_has_required_fields(extracted_context: dict | None) -> bool:
    if not extracted_context:
        return record(
            "Test 2: extracted_context has all required fields",
            False,
            "extracted_context is None",
        )
    missing = REQUIRED_FIELDS - extracted_context.keys()
    return record(
        "Test 2: extracted_context has all required fields",
        len(missing) == 0,
        f"missing fields: {sorted(missing)}" if missing else "",
    )


def test_decision_category_valid(extracted_context: dict | None) -> bool:
    value = (extracted_context or {}).get("decision_category")
    return record(
        "Test 3: decision_category is a valid enum value",
        value in VALID_DECISION_CATEGORIES,
        f"got {value!r}",
    )


def test_stakes_valid(extracted_context: dict | None) -> bool:
    value = (extracted_context or {}).get("stakes")
    return record(
        "Test 4: stakes is a valid enum value",
        value in VALID_STAKES,
        f"got {value!r}",
    )


def test_every_scored_candidate_has_transferability(scored_candidates: list) -> bool:
    missing = [c for c in scored_candidates if "transferability" not in c]
    return record(
        "Test 6: every scored candidate has a transferability field",
        len(missing) == 0,
        f"{len(missing)} candidate(s) missing transferability",
    )


def test_similarity_scores_in_range(scored_candidates: list) -> bool:
    invalid = [
        c
        for c in scored_candidates
        if not (0.0 <= c.get("transferability", {}).get("similarity_score", -1.0) <= 1.0)
    ]
    return record(
        "Test 7: every transferability object has similarity_score between 0.0 and 1.0",
        len(invalid) == 0,
        f"{len(invalid)} candidate(s) with out-of-range similarity_score",
    )


def test_differences_nonempty(scored_candidates: list) -> bool:
    empty = [
        c
        for c in scored_candidates
        if not c.get("transferability", {}).get("differences")
    ]
    return record(
        "Test 8: every transferability object has a non-empty differences list",
        len(empty) == 0,
        f"{len(empty)} candidate(s) with empty differences",
    )


def test_recommendation_valid(scored_candidates: list) -> bool:
    invalid = [
        c
        for c in scored_candidates
        if c.get("transferability", {}).get("recommendation") not in VALID_RECOMMENDATIONS
    ]
    return record(
        "Test 9: every transferability object has a valid recommendation value",
        len(invalid) == 0,
        f"{len(invalid)} candidate(s) with invalid recommendation",
    )


def test_compressed_candidates_count(compressed_candidates: list) -> bool:
    count = len(compressed_candidates)
    return record(
        "Test 11: compressed_candidates has between 1 and 6 items",
        MIN_COMPRESSED_CANDIDATES <= count <= MAX_COMPRESSED_CANDIDATES,
        f"got {count} items",
    )


def test_compressed_summary_nonempty(compressed_candidates: list) -> bool:
    empty = [c for c in compressed_candidates if not c.get("compressed_summary")]
    return record(
        "Test 12: every compressed candidate has a non-empty compressed_summary field",
        len(empty) == 0,
        f"{len(empty)} candidate(s) with empty compressed_summary",
    )


def test_low_confidence_is_bool(low_confidence) -> bool:
    return record(
        "Test 13: low_confidence field is set (True or False)",
        isinstance(low_confidence, bool),
        f"got {low_confidence!r} ({type(low_confidence).__name__})",
    )


def test_at_least_one_non_low_relevance(compressed_candidates: list) -> bool:
    non_low = [
        c
        for c in compressed_candidates
        if c.get("transferability", {}).get("recommendation") != "low_relevance"
    ]
    return record(
        "Test 14: at least one compressed candidate has recommendation != low_relevance",
        len(non_low) >= 1,
        "all compressed candidates are low_relevance",
    )


def main() -> None:
    print("== Stage 5 automated tests ==\n")

    state = build_state()

    state, _, test1_passed = run_node(
        state, context_extraction, "Test 1: context_extraction runs without error"
    )
    extracted_context = state.get("extracted_context")

    state = call_node_silently(state, triple_retrieval)

    state, _, test5_passed = run_node(
        state, transferability_scoring, "Test 5: transferability_scoring runs without error"
    )
    scored_candidates = state.get("scored_candidates") or []

    state, _, test10_passed = run_node(
        state, rerank_compress, "Test 10: rerank_compress runs without error"
    )
    compressed_candidates = state.get("compressed_candidates") or []
    low_confidence = state.get("low_confidence")

    results = [
        test1_passed,
        test_extracted_context_has_required_fields(extracted_context),
        test_decision_category_valid(extracted_context),
        test_stakes_valid(extracted_context),
        test5_passed,
        test_every_scored_candidate_has_transferability(scored_candidates),
        test_similarity_scores_in_range(scored_candidates),
        test_differences_nonempty(scored_candidates),
        test_recommendation_valid(scored_candidates),
        test10_passed,
        test_compressed_candidates_count(compressed_candidates),
        test_compressed_summary_nonempty(compressed_candidates),
        test_low_confidence_is_bool(low_confidence),
        test_at_least_one_non_low_relevance(compressed_candidates),
    ]

    passed_count = sum(1 for r in results if r)
    print("\n--- Summary ---")
    print(f"{passed_count}/{len(results)} tests passed")

    if required_failures > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
