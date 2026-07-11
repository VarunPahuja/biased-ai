"""
Stage 0 smoke test for the Gemini API connection.

Confirms that GOOGLE_API_KEY is set and valid by sending a single prompt to
Gemini 1.5 Flash and printing the response. Run this after setting up .env
to verify the primary LLM provider is reachable before building anything
that depends on it.
"""

import os

from dotenv import load_dotenv
import google.generativeai as genai

load_dotenv()

PROMPT = "Respond with exactly one sentence confirming you are working."
# CLAUDE.md specifies gemini-1.5-flash, but that model has been fully retired
# by Google (404 Not Found) as of this writing. Using gemini-2.5-flash until
# CLAUDE.md is updated to reflect the current model choice.
MODEL_NAME = "gemini-2.5-flash"


def main() -> None:
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GOOGLE_API_KEY is not set. Copy .env.example to .env and add your "
            "Gemini API key (get one at https://aistudio.google.com/app/apikey), "
            "then run this script again."
        )

    genai.configure(api_key=api_key)

    try:
        model = genai.GenerativeModel(MODEL_NAME)
        response = model.generate_content(PROMPT)
        text = (response.text or "").strip()
    except Exception as exc:
        raise RuntimeError(
            f"Gemini API call failed: {exc}. Check that GOOGLE_API_KEY in .env "
            "is valid and that the Gemini API is enabled for your project."
        ) from exc

    print(text)

    if not text:
        raise RuntimeError(
            "Gemini returned an empty response. Check your API key, quota, "
            "and the model name before proceeding."
        )

    print("Gemini: OK")


if __name__ == "__main__":
    main()
