"""Clarification node — generates a specific follow-up
question when retrieval confidence is low."""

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

FALLBACK_QUESTION = (
    "Could you tell me more specifically what decision you are facing "
    "and what your current situation is?"
)

PROMPT_TEMPLATE = """The user sent a message that was too vague to retrieve
relevant experiences from our {domain} knowledge base.

User message: {user_message}
What we extracted: {extracted_context}
Why confidence is low: the situation could not be matched
to specific experiences with sufficient similarity.

Generate ONE specific follow-up question that would help
clarify:
- What specific decision they are facing
- What their current situation actually is
- What constraints or context matter most

The question should feel like it comes from someone who
understood their message but needs one more specific detail.

Return ONLY valid JSON, no other text:
{{"question": "your specific follow-up question here"}}"""


def _log_interaction(prompt: str, response_text: str) -> None:
    """Write the full prompt and response to a timestamped debug log."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    log_path = LOGS_DIR / f"clarification_{timestamp}.log"
    try:
        with open(log_path, "w", encoding="utf-8") as f:
            f.write("=== PROMPT ===\n")
            f.write(prompt)
            f.write("\n\n=== RESPONSE ===\n")
            f.write(response_text)
    except Exception as exc:
        print(f"clarification: failed to write debug log {log_path}: {exc}")


def _parse_json_response(text: str) -> dict:
    """Parse a Gemini JSON response, tolerating markdown code fences."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()
    return json.loads(cleaned)


def clarification(state: PipelineState) -> dict:
    """
    LangGraph node: generates a clarifying question.

    Reads:  state["extracted_context"], state["user_message"], state["domain"]
    Writes: state["clarification_question"], state["clarification_needed"] = True
    """
    domain = state["domain"]
    user_message = state["user_message"]
    extracted_context = state.get("extracted_context")

    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        print("clarification: GOOGLE_API_KEY is not set, using fallback question")
        return {"clarification_question": FALLBACK_QUESTION, "clarification_needed": True}

    try:
        client = genai.Client(api_key=api_key)
    except Exception as exc:
        print(f"clarification: could not initialize Gemini client, using fallback question: {exc}")
        return {"clarification_question": FALLBACK_QUESTION, "clarification_needed": True}

    prompt = PROMPT_TEMPLATE.format(
        domain=domain,
        user_message=user_message,
        extracted_context=json.dumps(extracted_context or {}, indent=2),
    )

    try:
        response = client.models.generate_content(model=GEMINI_MODEL_PIPELINE, contents=prompt)
        response_text = (response.text or "").strip()
    except Exception as exc:
        print(f"clarification: Gemini call failed, using fallback question: {exc}")
        return {"clarification_question": FALLBACK_QUESTION, "clarification_needed": True}

    _log_interaction(prompt, response_text)

    try:
        parsed = _parse_json_response(response_text)
        question = parsed.get("question")
        if not question or not isinstance(question, str):
            raise ValueError("missing or empty 'question' field")
    except (json.JSONDecodeError, AttributeError, ValueError) as exc:
        print(f"clarification: could not parse Gemini response, using fallback question: {exc}")
        return {"clarification_question": FALLBACK_QUESTION, "clarification_needed": True}

    return {"clarification_question": question, "clarification_needed": True}
