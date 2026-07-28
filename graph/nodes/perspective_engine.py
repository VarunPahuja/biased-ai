"""Perspective Engine — generates N named, opinionated,
grounded perspectives from compressed candidates."""

import json
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from google import genai

from db.constants import GEMINI_MODEL_PIPELINE
from graph.nodes.transferability import VALID_RECOMMENDATIONS
from graph.state import PipelineState

load_dotenv()

LOGS_DIR = Path(__file__).resolve().parent.parent / "logs"

REQUIRED_FIELDS = {
    "person_id",
    "person_name",
    "stance",
    "reasoning",
    "bias_disclosure",
    "transferability_note",
    "grounded_in",
    "recommendation",
}

PROMPT_TEMPLATE = """You are generating named, opinionated perspectives for an
advisor system that deliberately refuses to give safe,
balanced answers. Each perspective must be grounded in
a specific real person's documented experience and beliefs.

User situation: {situation}
Domain: {domain}

Here are the experiences to ground perspectives in:
{compressed_candidates_json}

Generate one perspective per experience. Each perspective
must:
- Name the real person explicitly
- State their actual stance on the user's situation
  (not a balanced view — their genuine biased opinion)
- Ground the reasoning in their specific documented
  experience
- Include a bias disclosure (what makes this person
  biased and how that affects their advice)
- Include a transferability note (how well this applies
  to the user's specific situation)

Return ONLY valid JSON array, no other text:
[
  {{
    "person_id": "string",
    "person_name": "string",
    "stance": "one sentence, direct and opinionated —
               what they would actually say",
    "reasoning": "2-3 sentences grounded in their
                  documented experience",
    "bias_disclosure": "one sentence — what makes them
                        biased and toward what",
    "transferability_note": "one sentence — how well
                             this applies to the user",
    "grounded_in": "tuple_id of the experience this
                    is based on",
    "recommendation": "apply_directly | apply_with_caution
                       | low_relevance"
  }},
  ...
]

Critical rules:
- Never give a balanced or hedged stance — each person
  should sound like themselves, opinionated and direct
- bias_disclosure must name the specific bias, not just
  say "this person may be biased"
- reasoning must reference something specific from their
  documented experience, not generic advice
- Do not blend perspectives — each must be distinctly
  different from the others
- stance must be something the real person would
  actually say based on their documented beliefs"""

STRICT_RETRY_SUFFIX = """

Your previous response could not be parsed as JSON. Return ONLY
a single valid JSON array matching the schema above. No markdown
code fences, no commentary, no leading or trailing text."""


def _new_log_path() -> Path:
    """Create a fresh timestamped log path for one perspective_engine call."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    return LOGS_DIR / f"perspective_{timestamp}.log"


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
        print(f"perspective_engine: failed to write debug log {log_path}: {exc}")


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


def _call_gemini(client: genai.Client, prompt: str) -> str:
    response = client.models.generate_content(model=GEMINI_MODEL_PIPELINE, contents=prompt)
    return (response.text or "").strip()


def _validate_perspectives(perspectives: list) -> str | None:
    """Return an error message if the perspectives array is invalid, else None."""
    if not perspectives:
        return "expected a non-empty JSON array"
    for i, perspective in enumerate(perspectives):
        if not isinstance(perspective, dict):
            return f"item {i} is not a JSON object"
        missing = REQUIRED_FIELDS - perspective.keys()
        if missing:
            return f"item {i} missing required fields: {sorted(missing)}"
        if perspective["recommendation"] not in VALID_RECOMMENDATIONS:
            return f"item {i} has invalid recommendation: {perspective['recommendation']!r}"
    return None


def perspective_engine(state: PipelineState) -> dict:
    """
    LangGraph node: generates named perspectives.

    Reads:  state["compressed_candidates"], state["extracted_context"],
            state["domain"]
    Writes: state["perspectives"], state["error"] on failure
    """
    compressed_candidates = state.get("compressed_candidates") or []
    extracted_context = state.get("extracted_context")
    domain = state["domain"]

    if not compressed_candidates:
        return {"error": "perspective_engine failed: no compressed_candidates"}

    if not extracted_context:
        return {"error": "perspective_engine failed: no extracted_context"}

    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        return {"error": "perspective_engine failed: GOOGLE_API_KEY is not set"}

    try:
        client = genai.Client(api_key=api_key)
    except Exception as exc:
        return {"error": f"perspective_engine failed: could not initialize Gemini client: {exc}"}

    prompt = PROMPT_TEMPLATE.format(
        situation=extracted_context.get("situation", "not stated"),
        domain=domain,
        compressed_candidates_json=json.dumps(compressed_candidates, indent=2),
    )

    log_path = _new_log_path()

    try:
        response_text = _call_gemini(client, prompt)
    except Exception as exc:
        return {"error": f"perspective_engine failed: Gemini call failed: {exc}"}

    _log_interaction(log_path, prompt, response_text)

    perspectives = None
    validation_error = None
    try:
        perspectives = _parse_json_array_response(response_text)
        validation_error = _validate_perspectives(perspectives)
    except (json.JSONDecodeError, ValueError) as exc:
        validation_error = f"could not parse JSON: {exc}"

    if validation_error:
        retry_prompt = prompt + STRICT_RETRY_SUFFIX
        try:
            retry_response_text = _call_gemini(client, retry_prompt)
        except Exception as exc:
            return {"error": f"perspective_engine failed: Gemini retry call failed: {exc}"}

        _log_interaction(log_path, retry_prompt, retry_response_text)

        try:
            perspectives = _parse_json_array_response(retry_response_text)
            validation_error = _validate_perspectives(perspectives)
        except (json.JSONDecodeError, ValueError) as exc:
            validation_error = f"could not parse JSON on retry: {exc}"

        if validation_error:
            return {"error": f"perspective_engine failed: {validation_error}"}

    return {"perspectives": perspectives}
