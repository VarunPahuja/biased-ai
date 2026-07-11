"""
Stage 0 smoke test for the Groq API connection.

Confirms that GROQ_API_KEY is set and valid by sending a single prompt to
Groq's llama-3.1-8b-instant model and printing the response. This model is
the fallback LLM used when Gemini rate-limits or fails, so this script
verifies the fallback path is reachable before it is ever needed.
"""

import os

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

PROMPT = "Respond with exactly one sentence confirming you are working."
MODEL_NAME = "llama-3.1-8b-instant"


def main() -> None:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not set. Copy .env.example to .env and add your "
            "Groq API key (get one at https://console.groq.com/keys), then "
            "run this script again."
        )

    client = Groq(api_key=api_key)

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[{"role": "user", "content": PROMPT}],
        )
        text = (response.choices[0].message.content or "").strip()
    except Exception as exc:
        raise RuntimeError(
            f"Groq API call failed: {exc}. Check that GROQ_API_KEY in .env "
            "is valid and that the model name is still available on Groq."
        ) from exc

    print(text)

    if not text:
        raise RuntimeError(
            "Groq returned an empty response. Check your API key, quota, "
            "and the model name before proceeding."
        )

    print("Groq: OK")


if __name__ == "__main__":
    main()
