"""
Standalone validation script for the Stage 2 extraction outputs.

Reads extraction/extracted/tuples.json and extraction/extracted/profiles.json
and checks them against the schema defined in CLAUDE.md. Does not call any
LLM and does not touch the corpus. Safe to run at any time.

Run with: uv run extraction/validate.py
"""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TUPLES_PATH = REPO_ROOT / "extraction" / "extracted" / "tuples.json"
PROFILES_PATH = REPO_ROOT / "extraction" / "extracted" / "profiles.json"

REQUIRED_TUPLE_FIELDS = [
    "tuple_id",
    "person_id",
    "domain",
    "decision_category",
    "decision_context",
    "situation",
    "options_considered",
    "decision_made",
    "reasoning",
    "outcome",
    "hindsight",
    "confidence_in_hindsight",
    "stage",
    "stakes",
    "geography",
    "source_url",
    "source_excerpt",
]

VALID_DECISION_CATEGORIES = {
    "resource",
    "people",
    "strategy",
    "execution",
    "exit",
}
VALID_CONFIDENCE_IN_HINDSIGHT = {"high", "medium", "low"}
VALID_STAGE = {"idea", "pre-revenue", "early", "growth"}
VALID_STAKES = {"low", "medium", "high", "existential"}

REQUIRED_PROFILE_FIELDS = [
    "person_id",
    "name",
    "domain",
    "core_beliefs",
    "risk_tolerance",
    "known_biases",
    "anti_beliefs",
    "stage_context",
    "funding_stance",
    "writing_voice",
    "source_urls",
]

VALID_FUNDING_STANCE = {"bootstrap", "vc", "neutral"}

required_failures = 0
tuples_total = 0
tuples_passed = 0
profiles_total = 0
profiles_passed = 0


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


def is_empty(value) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    if isinstance(value, list):
        return len(value) == 0
    return False


def load_json(path: Path):
    if not path.exists():
        print(f"[FAIL] {path.name}: file not found at {path}")
        sys.exit(1)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"[FAIL] {path.name}: could not parse as JSON - {exc}")
        sys.exit(1)


def validate_tuple(t: dict, index: int) -> None:
    global tuples_total, tuples_passed
    tuples_total += 1
    label = t.get("tuple_id") or f"<missing tuple_id, index {index}>"
    ok = True

    for field in REQUIRED_TUPLE_FIELDS:
        field_ok = field in t and not is_empty(t[field])
        if not record(
            f"tuple {label}: field '{field}' present and non-empty",
            field_ok,
            f"value: {t.get(field)!r}",
        ):
            ok = False

    if "decision_category" in t:
        if not record(
            f"tuple {label}: decision_category is a valid enum value",
            t["decision_category"] in VALID_DECISION_CATEGORIES,
            f"got {t['decision_category']!r}",
        ):
            ok = False

    if "decision_context" in t:
        if not record(
            f"tuple {label}: decision_context is non-empty",
            not is_empty(t["decision_context"]),
        ):
            ok = False

    if "confidence_in_hindsight" in t:
        if not record(
            f"tuple {label}: confidence_in_hindsight is a valid enum value",
            t["confidence_in_hindsight"] in VALID_CONFIDENCE_IN_HINDSIGHT,
            f"got {t['confidence_in_hindsight']!r}",
        ):
            ok = False

    if "stakes" in t:
        if not record(
            f"tuple {label}: stakes is a valid enum value",
            t["stakes"] in VALID_STAKES,
            f"got {t['stakes']!r}",
        ):
            ok = False

    if "stage" in t:
        if not record(
            f"tuple {label}: stage is a valid enum value",
            t["stage"] in VALID_STAGE,
            f"got {t['stage']!r}",
        ):
            ok = False

    if "source_excerpt" in t:
        if not record(
            f"tuple {label}: source_excerpt is non-empty",
            not is_empty(t["source_excerpt"]),
        ):
            ok = False

    if ok:
        tuples_passed += 1


def validate_profile(p: dict, index: int) -> None:
    global profiles_total, profiles_passed
    profiles_total += 1
    label = p.get("person_id") or f"<missing person_id, index {index}>"
    ok = True

    for field in REQUIRED_PROFILE_FIELDS:
        field_ok = field in p and not is_empty(p[field])
        if not record(
            f"profile {label}: field '{field}' present and non-empty",
            field_ok,
            f"value: {p.get(field)!r}",
        ):
            ok = False

    if "core_beliefs" in p and isinstance(p["core_beliefs"], list):
        if not record(
            f"profile {label}: core_beliefs has at least 2 items",
            len(p["core_beliefs"]) >= 2,
            f"found {len(p['core_beliefs'])}",
        ):
            ok = False

    if "known_biases" in p and isinstance(p["known_biases"], list):
        if not record(
            f"profile {label}: known_biases has at least 2 items",
            len(p["known_biases"]) >= 2,
            f"found {len(p['known_biases'])}",
        ):
            ok = False

    if "funding_stance" in p:
        if not record(
            f"profile {label}: funding_stance is a valid enum value",
            p["funding_stance"] in VALID_FUNDING_STANCE,
            f"got {p['funding_stance']!r}",
        ):
            ok = False

    if ok:
        profiles_passed += 1


def main() -> None:
    tuples = load_json(TUPLES_PATH)
    profiles = load_json(PROFILES_PATH)

    print(f"== Validating {len(tuples)} tuples from {TUPLES_PATH.relative_to(REPO_ROOT)} ==")
    for i, t in enumerate(tuples):
        validate_tuple(t, i)

    print(f"\n== Validating {len(profiles)} profiles from {PROFILES_PATH.relative_to(REPO_ROOT)} ==")
    for i, p in enumerate(profiles):
        validate_profile(p, i)

    print("\n--- Summary ---")
    print(f"{tuples_passed}/{tuples_total} tuples valid")
    print(f"{profiles_passed}/{profiles_total} profiles valid")
    print(f"Required checks failed: {required_failures}")

    if required_failures > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
