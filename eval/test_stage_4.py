"""
Stage 4 automated test suite.

Verifies graph/nodes/triple_retrieval.py against a single hardcoded
extracted_context: checks that all three retrieval strategies fire,
candidates are deduplicated and well-formed, and forced disagreement
surfaces genuine opposing viewpoints. Assumes db/seed.py has already been
run successfully (Stage 3) — this script only reads, it does not seed.

Run with: uv run eval/test_stage_4.py
"""

import sys
from pathlib import Path

# Running this script directly (`uv run eval/test_stage_4.py`) puts eval/ on
# sys.path, not the repo root, which breaks the `from graph.xxx import ...`
# absolute imports used throughout the graph package. Add the repo root explicitly.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from graph.nodes.triple_retrieval import (
    STRATEGY_BELIEF_SIMILARITY,
    STRATEGY_FORCED_DISAGREEMENT,
    STRATEGY_SITUATION_SIMILARITY,
    triple_retrieval,
)

TEST_CONTEXT = {
    "situation": (
        "I am a solo founder with a working product making $2000/month. "
        "A VC firm has offered me $500k seed funding. I am unsure whether "
        "to take it or stay bootstrapped."
    ),
    "decision_category": "resource",
    "stakes": "high",
    "endeavor_stage": "early",
    "geography": "India",
    "constraints": "small team, limited runway",
    "domain": "founder decisions",
}

VALID_STRATEGIES = {
    STRATEGY_SITUATION_SIMILARITY,
    STRATEGY_BELIEF_SIMILARITY,
    STRATEGY_FORCED_DISAGREEMENT,
}
MIN_DISTINCT_PEOPLE = 3
MIN_SITUATION_SIMILARITY_RESULTS = 5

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
    """Build a PipelineState-shaped dict with a hardcoded extracted_context.

    Only extracted_context and domain are read by triple_retrieval, but the
    rest of the fields are included so this matches the real shape of
    graph/state.py's PipelineState.
    """
    return {
        "user_message": TEST_CONTEXT["situation"],
        "extracted_context": TEST_CONTEXT,
        "retrieved_candidates": None,
        "scored_candidates": None,
        "compressed_candidates": None,
        "perspectives": None,
        "response": None,
        "domain": TEST_CONTEXT["domain"],
        "low_confidence": False,
        "clarification_needed": False,
        "clarification_question": None,
        "error": None,
    }


def test_runs_without_error(result: dict) -> bool:
    error = result.get("error")
    return record(
        "Test 1: triple_retrieval runs without error given TEST_CONTEXT",
        error is None,
        f"result contained error: {error}",
    )


def test_returns_nonempty_list(candidates: list) -> bool:
    return record(
        "Test 2: returns a list of candidates (non-empty)",
        isinstance(candidates, list) and len(candidates) > 0,
        f"got {candidates!r}" if not candidates else "",
    )


def test_every_candidate_has_tuple_id(candidates: list) -> bool:
    missing = [c for c in candidates if not c.get("tuple_id")]
    return record(
        "Test 3: every candidate has a tuple_id field",
        len(missing) == 0,
        f"{len(missing)} candidate(s) missing tuple_id",
    )


def test_every_candidate_has_valid_strategy(candidates: list) -> bool:
    invalid = [c for c in candidates if c.get("retrieval_strategy") not in VALID_STRATEGIES]
    return record(
        "Test 4: every candidate has a retrieval_strategy field with a valid value",
        len(invalid) == 0,
        f"{len(invalid)} candidate(s) with missing/invalid retrieval_strategy",
    )


def test_no_duplicate_tuple_ids(candidates: list) -> bool:
    tuple_ids = [c.get("tuple_id") for c in candidates]
    passed = len(tuple_ids) == len(set(tuple_ids))
    return record(
        "Test 5: no duplicate tuple_ids in results",
        passed,
        f"{len(tuple_ids)} candidates, {len(set(tuple_ids))} distinct tuple_ids",
    )


def test_at_least_two_strategies_present(by_strategy: dict) -> bool:
    present = {strategy for strategy, items in by_strategy.items() if items}
    return record(
        "Test 6: results include candidates from at least 2 different retrieval strategies",
        len(present) >= 2,
        f"strategies present: {present}",
    )


def test_at_least_three_distinct_people(candidates: list) -> bool:
    people = {
        c["metadata"]["person_id"]
        for c in candidates
        if c.get("metadata", {}).get("person_id")
    }
    return record(
        "Test 7: results include tuples from at least 3 different people",
        len(people) >= MIN_DISTINCT_PEOPLE,
        f"{len(people)} distinct people: {people}",
    )


def test_forced_disagreement_nonempty(by_strategy: dict) -> bool:
    count = len(by_strategy.get(STRATEGY_FORCED_DISAGREEMENT, []))
    return record(
        "Test 8: forced_disagreement strategy returned at least 1 result",
        count >= 1,
        f"got {count} results",
    )


def test_situation_similarity_min_results(by_strategy: dict) -> bool:
    count = len(by_strategy.get(STRATEGY_SITUATION_SIMILARITY, []))
    return record(
        "Test 9: situation_similarity strategy returned at least 5 results",
        count >= MIN_SITUATION_SIMILARITY_RESULTS,
        f"got {count} results",
    )


def test_belief_similarity_nonempty(by_strategy: dict) -> bool:
    count = len(by_strategy.get(STRATEGY_BELIEF_SIMILARITY, []))
    return record(
        "Test 10: belief_similarity strategy returned at least 1 result",
        count >= 1,
        f"got {count} results",
    )


def main() -> None:
    print("== Stage 4 automated tests ==\n")

    state = build_state()
    try:
        result = triple_retrieval(state)
    except Exception as exc:
        record(
            "Test 1: triple_retrieval runs without error given TEST_CONTEXT",
            False,
            f"raised {type(exc).__name__}: {exc}",
        )
        print("\n--- Summary ---")
        print("0/10 tests passed")
        sys.exit(1)

    candidates = result.get("retrieved_candidates") or []

    by_strategy: dict[str, list] = {}
    for c in candidates:
        by_strategy.setdefault(c.get("retrieval_strategy"), []).append(c)

    results = [
        test_runs_without_error(result),
        test_returns_nonempty_list(candidates),
        test_every_candidate_has_tuple_id(candidates),
        test_every_candidate_has_valid_strategy(candidates),
        test_no_duplicate_tuple_ids(candidates),
        test_at_least_two_strategies_present(by_strategy),
        test_at_least_three_distinct_people(candidates),
        test_forced_disagreement_nonempty(by_strategy),
        test_situation_similarity_min_results(by_strategy),
        test_belief_similarity_nonempty(by_strategy),
    ]

    passed_count = sum(1 for r in results if r)
    print("\n--- Summary ---")
    print(f"{passed_count}/{len(results)} tests passed")

    if required_failures > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
