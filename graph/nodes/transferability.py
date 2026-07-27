"""Transferability scoring node — scores retrieved candidates
against user context in a single batched Gemini call."""

import json
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from google import genai

from db.constants import GEMINI_MODEL_PIPELINE
from graph.state import PipelineState

load_dotenv()

LOGS_DIR = Path(__file__).resolve().parent.parent / "logs"

TUPLES_PATH = Path(__file__).resolve().parent.parent.parent / "extraction" / "extracted" / "tuples.json"
TUPLE_LOOKUP: dict = {t["tuple_id"]: t for t in json.loads(TUPLES_PATH.read_text(encoding="utf-8"))}

VALID_RECOMMENDATIONS = {"apply_directly", "apply_with_caution", "low_relevance"}
DEFAULT_SIMILARITY_SCORE = 0.5
DEFAULT_RECOMMENDATION = "apply_with_caution"

PROMPT_TEMPLATE = """You are scoring how well each experience transfers to a
user's current situation.

User context:
- Situation: {situation}
- Decision category: {decision_category}
- Stakes: {stakes}
- Stage: {endeavor_stage}
- Geography: {geography}
- Constraints: {constraints}

Score each of the following experiences for transferability.
For each, identify specific differences that would affect
whether this experience applies to the user's situation.

Experiences to score:
{experiences_json}

Return ONLY a valid JSON array, one object per experience,
in the same order as the input. No other text:
[
  {{
    "tuple_id": "...",
    "similarity_score": 0.0-1.0,
    "differences": ["specific difference 1", ...],
    "recommendation": "apply_directly | apply_with_caution | low_relevance",
    "time_pressure_match": true or false,
    "reversibility_match": true or false,
    "authority_match": true or false
  }},
  ...
]

Scoring guidance:
- similarity_score 0.8-1.0: very similar situation,
  stakes, stage, and geography
- similarity_score 0.5-0.7: similar core situation but
  meaningful differences in context
- similarity_score 0.0-0.4: different enough that direct
  application is risky
- differences must be SPECIFIC: not "different context"
  but "user is in India, source person was in US with
  access to different VC ecosystem"
- recommendation must be exactly one of the three values"""


def _new_log_path() -> Path:
    """Create a fresh timestamped log path for one transferability_scoring call."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    return LOGS_DIR / f"transferability_{timestamp}.log"


def _log_interaction(log_path: Path, prompt: str, response_text: str) -> None:
    """Append a prompt/response exchange to the given debug log."""
    try:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write("=== PROMPT ===\n")
            f.write(prompt)
            f.write("\n\n=== RESPONSE ===\n")
            f.write(response_text)
            f.write("\n\n")
    except Exception as exc:
        print(f"transferability: failed to write debug log {log_path}: {exc}")


def _log_missing_ids(log_path: Path, missing_ids: set) -> None:
    """Append a note listing tuple_ids missing from the batched response."""
    try:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write("=== MISSING TUPLE_IDS (retrying individually) ===\n")
            f.write(f"{sorted(missing_ids)}\n\n")
    except Exception as exc:
        print(f"transferability: failed to write debug log {log_path}: {exc}")


def _parse_json_array_response(text: str) -> list:
    """Parse a Gemini JSON array response, tolerating markdown code fences."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()
    parsed = json.loads(cleaned)
    if not isinstance(parsed, list):
        raise ValueError("expected a JSON array")
    return parsed


def _build_experience_entry(candidate: dict) -> dict:
    """Build the compact experience representation sent to Gemini for scoring.

    retrieved_candidates only carry a concatenated document string and a
    handful of metadata fields (see db/chroma_store.py) — decision_made,
    reasoning, outcome, and hindsight are not stored there. Those fields are
    pulled from extraction/extracted/tuples.json, keyed by tuple_id.
    """
    tuple_id = candidate.get("tuple_id")
    full = TUPLE_LOOKUP.get(tuple_id, {})
    metadata = candidate.get("metadata", {}) or {}
    return {
        "tuple_id": tuple_id,
        "person": metadata.get("person_id", full.get("person_id", "")),
        "situation": full.get("situation", ""),
        "decision_made": full.get("decision_made", ""),
        "reasoning": full.get("reasoning", ""),
        "outcome": full.get("outcome", ""),
        "hindsight": full.get("hindsight", ""),
        "stakes": metadata.get("stakes", full.get("stakes", "")),
        "endeavor_stage": metadata.get("endeavor_stage", full.get("stage", "")),
        "geography": metadata.get("geography", full.get("geography", "")),
    }


def _default_transferability(tuple_id: str) -> dict:
    """Fallback transferability object used when scoring fails for a candidate."""
    return {
        "tuple_id": tuple_id,
        "similarity_score": DEFAULT_SIMILARITY_SCORE,
        "differences": [],
        "recommendation": DEFAULT_RECOMMENDATION,
        "time_pressure_match": False,
        "reversibility_match": False,
        "authority_match": False,
    }


def _sanitize_transferability_item(item: dict, tuple_id: str) -> dict:
    """Coerce a single Gemini-scored item into a valid transferability object."""
    try:
        similarity_score = float(item.get("similarity_score", DEFAULT_SIMILARITY_SCORE))
    except (TypeError, ValueError):
        similarity_score = DEFAULT_SIMILARITY_SCORE
    similarity_score = max(0.0, min(1.0, similarity_score))

    differences = item.get("differences", [])
    if not isinstance(differences, list):
        differences = []
    differences = [str(d) for d in differences]

    recommendation = item.get("recommendation")
    if recommendation not in VALID_RECOMMENDATIONS:
        recommendation = DEFAULT_RECOMMENDATION

    return {
        "tuple_id": tuple_id,
        "similarity_score": similarity_score,
        "differences": differences,
        "recommendation": recommendation,
        "time_pressure_match": bool(item.get("time_pressure_match", False)),
        "reversibility_match": bool(item.get("reversibility_match", False)),
        "authority_match": bool(item.get("authority_match", False)),
    }


def transferability_scoring(state: PipelineState) -> dict:
    """
    LangGraph node: scores all candidates in one batched call.

    Reads:  state["retrieved_candidates"], state["extracted_context"],
            state["domain"]
    Writes: state["scored_candidates"], state["error"] on failure
    """
    candidates = state.get("retrieved_candidates") or []
    context = state.get("extracted_context")

    if not candidates:
        return {"scored_candidates": []}

    if not context:
        return {"error": "transferability_scoring: no extracted_context"}

    experiences = [_build_experience_entry(c) for c in candidates]

    prompt = PROMPT_TEMPLATE.format(
        situation=context.get("situation", "not stated"),
        decision_category=context.get("decision_category", "not stated"),
        stakes=context.get("stakes", "not stated"),
        endeavor_stage=context.get("endeavor_stage", "not stated"),
        geography=context.get("geography", "not stated"),
        constraints=context.get("constraints", "not stated"),
        experiences_json=json.dumps(experiences, indent=2),
    )

    api_key = os.getenv("GOOGLE_API_KEY")
    scored_by_id: dict = {}

    if not api_key:
        print("transferability_scoring: GOOGLE_API_KEY is not set, using default scores")
    else:
        try:
            client = genai.Client(api_key=api_key)
            log_path = _new_log_path()

            response = client.models.generate_content(model=GEMINI_MODEL_PIPELINE, contents=prompt)
            response_text = (response.text or "").strip()
            _log_interaction(log_path, prompt, response_text)
            parsed = _parse_json_array_response(response_text)

            raw_by_id: dict = {}
            duplicate_ids: list = []
            for item in parsed:
                tuple_id = item.get("tuple_id")
                if not tuple_id:
                    continue
                if tuple_id in raw_by_id:
                    duplicate_ids.append(tuple_id)
                raw_by_id[tuple_id] = item

            if duplicate_ids:
                print(f"transferability_scoring: duplicate tuple_id(s) in response: {duplicate_ids}")

            input_ids = {c.get("tuple_id") for c in candidates if c.get("tuple_id")}
            missing_ids = input_ids - raw_by_id.keys()

            if missing_ids:
                _log_missing_ids(log_path, missing_ids)
                missing_candidates = [c for c in candidates if c.get("tuple_id") in missing_ids]
                retry_experiences = [_build_experience_entry(c) for c in missing_candidates]
                retry_prompt = PROMPT_TEMPLATE.format(
                    situation=context.get("situation", "not stated"),
                    decision_category=context.get("decision_category", "not stated"),
                    stakes=context.get("stakes", "not stated"),
                    endeavor_stage=context.get("endeavor_stage", "not stated"),
                    geography=context.get("geography", "not stated"),
                    constraints=context.get("constraints", "not stated"),
                    experiences_json=json.dumps(retry_experiences, indent=2),
                )
                try:
                    retry_response = client.models.generate_content(
                        model=GEMINI_MODEL_PIPELINE, contents=retry_prompt
                    )
                    retry_response_text = (retry_response.text or "").strip()
                    _log_interaction(log_path, retry_prompt, retry_response_text)
                    retry_parsed = _parse_json_array_response(retry_response_text)
                    for item in retry_parsed:
                        tuple_id = item.get("tuple_id")
                        if tuple_id in missing_ids:
                            raw_by_id[tuple_id] = item
                except Exception as exc:
                    print(
                        "transferability_scoring: retry call/parse failed for missing "
                        f"IDs, falling through to default scores for those candidates: {exc}"
                    )

            for tuple_id, item in raw_by_id.items():
                scored_by_id[tuple_id] = _sanitize_transferability_item(item, tuple_id)
        except Exception as exc:
            print(f"transferability_scoring: Gemini call/parse failed, using default scores: {exc}")

    scored_candidates = []
    for candidate in candidates:
        tuple_id = candidate.get("tuple_id")
        transferability = scored_by_id.get(tuple_id) or _default_transferability(tuple_id)
        scored = dict(candidate)
        scored["transferability"] = transferability
        scored_candidates.append(scored)

    return {"scored_candidates": scored_candidates}
