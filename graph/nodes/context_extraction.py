"""Context extraction node — extracts structured context from
the user's freeform message using Gemini."""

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

VALID_DECISION_CATEGORIES = {"resource", "people", "strategy", "execution", "exit"}
VALID_STAKES = {"low", "medium", "high", "existential"}
VALID_ENDEAVOR_STAGES = {"idea", "pre-revenue", "early", "growth"}
REQUIRED_FIELDS = {
    "situation",
    "decision_category",
    "stakes",
    "endeavor_stage",
    "geography",
    "constraints",
    "domain",
}

PROMPT_TEMPLATE = """You are extracting structured context from a user's question
or situation description for an experience retrieval system in the domain of {domain}.

User message: {user_message}

Extract the following fields. If a field cannot be determined
from the message, use "not stated".

Return ONLY valid JSON, no other text:
{{
  "situation": "one sentence describing what the person is
                facing right now",
  "decision_category": "resource | people | strategy |
                         execution | exit",
  "stakes": "low | medium | high | existential",
  "endeavor_stage": "idea | pre-revenue | early | growth",
  "geography": "country or region if mentioned, or
                'not stated'",
  "constraints": "key constraints mentioned, or 'not stated'",
  "domain": "{domain}"
}}

Rules for extraction:
- situation must be a single clear sentence, not a question
- decision_category must be exactly one of the five values
- stakes and endeavor_stage must be exactly one of their
  valid values
- If the user message is too vague to extract a meaningful
  situation, set situation to "not stated" — do not invent"""

STRICT_RETRY_SUFFIX = """

Your previous response could not be parsed as JSON. Return ONLY
a single valid JSON object matching the schema above. No markdown
code fences, no commentary, no leading or trailing text."""


def _log_interaction(prompt: str, response_text: str) -> None:
    """Append the full prompt and response to a timestamped debug log."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    log_path = LOGS_DIR / f"context_extraction_{timestamp}.log"
    try:
        with open(log_path, "w", encoding="utf-8") as f:
            f.write("=== PROMPT ===\n")
            f.write(prompt)
            f.write("\n\n=== RESPONSE ===\n")
            f.write(response_text)
    except Exception as exc:
        print(f"context_extraction: failed to write debug log {log_path}: {exc}")


def _parse_json_response(text: str) -> dict:
    """Parse a Gemini JSON response, tolerating markdown code fences."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()
    return json.loads(cleaned)


def _call_gemini(client: genai.Client, prompt: str) -> str:
    response = client.models.generate_content(model=GEMINI_MODEL_PIPELINE, contents=prompt)
    return (response.text or "").strip()


def _validate_context(context: dict) -> str | None:
    """Return an error message if the extracted context is invalid, else None."""
    missing = REQUIRED_FIELDS - context.keys()
    if missing:
        return f"missing required fields: {sorted(missing)}"
    if context["decision_category"] not in VALID_DECISION_CATEGORIES:
        return f"invalid decision_category: {context['decision_category']!r}"
    if context["stakes"] not in VALID_STAKES:
        return f"invalid stakes: {context['stakes']!r}"
    if context["endeavor_stage"] not in VALID_ENDEAVOR_STAGES:
        return f"invalid endeavor_stage: {context['endeavor_stage']!r}"
    return None


def context_extraction(state: PipelineState) -> dict:
    """
    LangGraph node: extracts structured context from user message.

    Reads:  state["user_message"], state["domain"]
    Writes: state["extracted_context"], state["clarification_needed"],
            state["clarification_question"], state["error"] on failure
    """
    user_message = state["user_message"]
    domain = state["domain"]

    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        return {"error": "context_extraction failed: GOOGLE_API_KEY is not set"}

    try:
        client = genai.Client(api_key=api_key)
    except Exception as exc:
        return {"error": f"context_extraction failed: could not initialize Gemini client: {exc}"}

    prompt = PROMPT_TEMPLATE.format(domain=domain, user_message=user_message)

    try:
        response_text = _call_gemini(client, prompt)
    except Exception as exc:
        return {"error": f"context_extraction failed: Gemini call failed: {exc}"}

    _log_interaction(prompt, response_text)

    context = None
    validation_error = None
    try:
        context = _parse_json_response(response_text)
        validation_error = _validate_context(context)
    except (json.JSONDecodeError, AttributeError) as exc:
        validation_error = f"could not parse JSON: {exc}"

    if validation_error:
        retry_prompt = prompt + STRICT_RETRY_SUFFIX
        try:
            retry_response_text = _call_gemini(client, retry_prompt)
        except Exception as exc:
            return {"error": f"context_extraction failed: Gemini retry call failed: {exc}"}

        _log_interaction(retry_prompt, retry_response_text)

        try:
            context = _parse_json_response(retry_response_text)
            validation_error = _validate_context(context)
        except (json.JSONDecodeError, AttributeError) as exc:
            validation_error = f"could not parse JSON on retry: {exc}"

        if validation_error:
            return {"error": f"context_extraction failed: {validation_error}"}

    # Gate: each API call is stateless, so a user answering a clarification
    # question has no memory of the prior turn on the backend. Without this
    # gate, a message that Gemini still extracts as "not stated" (e.g. a short
    # follow-up like "just the funding amount") re-triggers clarification
    # forever. Any message with 8+ words or a number is treated as sufficient
    # context and forced through rather than looping. See ADR-17.
    word_count = len(user_message.split())
    has_numbers = any(c.isdigit() for c in user_message)
    has_sufficient_context = word_count >= 8 or has_numbers

    if has_sufficient_context:
        if not context.get("situation") or context.get("situation") == "not stated":
            context["situation"] = user_message[:300]
        context["domain"] = domain
        return {
            "extracted_context": context,
            "clarification_needed": False,
            "clarification_question": None,
        }

    if context["situation"] == "not stated":
        return {
            "extracted_context": context,
            "clarification_needed": True,
            "clarification_question": (
                "Could you describe the specific decision you're facing right now — "
                "what are you trying to decide between?"
            ),
        }

    return {
        "extracted_context": context,
        "clarification_needed": False,
        "clarification_question": None,
    }
