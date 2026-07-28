"""
Stage 6 automated test suite.

Runs the full LangGraph pipeline end-to-end via run_pipeline() — from a raw
user message through context_extraction, triple_retrieval,
transferability_scoring, rerank_compress, the conditional edge, and either
perspective_engine or clarification, to response_assembly. Assumes
db/seed.py has already been run successfully (Stage 3) and GOOGLE_API_KEY
is set in .env — this exercises real Gemini calls, not mocks.

Run with: uv run eval/test_stage_6.py
"""

import sys

sys.path.insert(0, ".")

from db.constants import DEFAULT_DOMAIN
from graph.nodes.perspective_engine import REQUIRED_FIELDS
from graph.pipeline import run_pipeline

TEST_MESSAGE = (
    "I am a solo founder in India. I have been bootstrapping for 18 months "
    "and just reached $2k MRR. A VC firm reached out offering $500k seed. "
    "I am not sure whether to take it or keep going alone."
)

VAGUE_MESSAGE = "should i do it"

QUERY_CONTEXT_REQUIRED_FIELDS = {
    "situation",
    "decision_category",
    "stakes",
    "endeavor_stage",
    "geography",
}

MIN_BIAS_DISCLOSURE_LENGTH = 30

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


def run_pipeline_safely(message: str) -> tuple[dict, bool, str]:
    """Call run_pipeline(), catching any exception rather than letting it
    propagate, so the test suite can report a clean PASS/FAIL."""
    try:
        response = run_pipeline(message)
        return response, True, ""
    except Exception as exc:
        return {}, False, f"raised {type(exc).__name__}: {exc}"


def test_perspective_fields(perspectives: list) -> bool:
    missing_by_index = {}
    for i, p in enumerate(perspectives):
        missing = REQUIRED_FIELDS - p.keys()
        if missing:
            missing_by_index[i] = sorted(missing)
    return record(
        "Test 5: every perspective has all required fields",
        len(missing_by_index) == 0,
        f"perspectives missing fields: {missing_by_index}" if missing_by_index else "",
    )


def test_stances_distinct(perspectives: list) -> bool:
    stances = [p.get("stance", "").strip() for p in perspectives]
    unique_stances = set(stances)
    return record(
        "Test 6: no two perspectives have identical stance text",
        len(unique_stances) == len(stances),
        f"{len(stances) - len(unique_stances)} duplicate stance(s) found",
    )


def test_bias_disclosures_specific(perspectives: list) -> bool:
    short = [
        p.get("person_id", "?")
        for p in perspectives
        if len(p.get("bias_disclosure", "")) <= MIN_BIAS_DISCLOSURE_LENGTH
    ]
    return record(
        "Test 7: every perspective has a non-empty, specific bias_disclosure (> 30 chars)",
        len(short) == 0,
        f"too-short bias_disclosure for: {short}" if short else "",
    )


def test_query_context(response: dict) -> bool:
    query_context = response.get("query_context")
    if not isinstance(query_context, dict):
        return record(
            "Test 8: response has query_context key with required fields",
            False,
            f"query_context is {type(query_context).__name__}, not dict",
        )
    missing = QUERY_CONTEXT_REQUIRED_FIELDS - query_context.keys()
    return record(
        "Test 8: response has query_context key with required fields",
        len(missing) == 0,
        f"missing fields: {sorted(missing)}" if missing else "",
    )


def test_low_confidence_is_bool(response: dict) -> bool:
    value = response.get("low_confidence")
    return record(
        "Test 9: response has low_confidence key (bool)",
        isinstance(value, bool),
        f"got {value!r} ({type(value).__name__})",
    )


def test_domain(response: dict) -> bool:
    value = response.get("domain")
    return record(
        "Test 10: response has domain key equal to DEFAULT_DOMAIN",
        value == DEFAULT_DOMAIN,
        f"got {value!r}, expected {DEFAULT_DOMAIN!r}",
    )


def test_vague_branch(response: dict) -> bool:
    clarification_needed = response.get("clarification_needed") is True
    perspectives_nonempty = bool(response.get("perspectives"))
    return record(
        "Test 12: vague message triggers clarification_needed=True or returns perspectives",
        clarification_needed or perspectives_nonempty,
        f"clarification_needed={response.get('clarification_needed')!r}, "
        f"perspectives={response.get('perspectives')!r}",
    )


def main() -> None:
    print("== Stage 6 automated tests ==\n")

    response, test1_passed, test1_reason = run_pipeline_safely(TEST_MESSAGE)
    record("Test 1: pipeline runs without error", test1_passed, test1_reason)

    test2_passed = record(
        "Test 2: response is a dict",
        isinstance(response, dict),
        f"got {type(response).__name__}",
    )

    test3_passed = record(
        "Test 3: response has perspectives key",
        "perspectives" in response,
        "no 'perspectives' key in response" if isinstance(response, dict) else "",
    )

    perspectives = response.get("perspectives") if isinstance(response, dict) else None
    perspectives = perspectives or []

    test4_passed = record(
        "Test 4: perspectives is a non-empty list",
        isinstance(perspectives, list) and len(perspectives) > 0,
        f"got {perspectives!r}",
    )

    results = [
        test1_passed,
        test2_passed,
        test3_passed,
        test4_passed,
        test_perspective_fields(perspectives),
        test_stances_distinct(perspectives),
        test_bias_disclosures_specific(perspectives),
        test_query_context(response if isinstance(response, dict) else {}),
        test_low_confidence_is_bool(response if isinstance(response, dict) else {}),
        test_domain(response if isinstance(response, dict) else {}),
    ]

    vague_response, test11_passed, test11_reason = run_pipeline_safely(VAGUE_MESSAGE)
    record("Test 11: pipeline runs without error on vague message", test11_passed, test11_reason)
    results.append(test11_passed)
    results.append(test_vague_branch(vague_response if isinstance(vague_response, dict) else {}))

    passed_count = sum(1 for r in results if r)
    print("\n--- Summary ---")
    print(f"{passed_count}/{len(results)} tests passed")

    if required_failures > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
