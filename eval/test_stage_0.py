"""
Stage 0 automated test suite.

Verifies that both LLM API keys are configured and working, and that the
.env file is properly excluded from git so no secrets ever get committed.
Run with: uv run eval/test_stage_0.py
"""

import os
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(REPO_ROOT / ".env")

results = []


def record(name: str, passed: bool, reason: str = "") -> None:
    status = "PASS" if passed else "FAIL"
    line = f"[{status}] {name}"
    if not passed and reason:
        line += f" — {reason}"
    print(line)
    results.append(passed)


def test_google_api_key_set() -> None:
    key = os.getenv("GOOGLE_API_KEY")
    record("Test 1: GOOGLE_API_KEY is set and non-empty", bool(key), "GOOGLE_API_KEY missing or empty in .env")


def test_groq_api_key_set() -> None:
    key = os.getenv("GROQ_API_KEY")
    record("Test 2: GROQ_API_KEY is set and non-empty", bool(key), "GROQ_API_KEY missing or empty in .env")


def test_gemini_call() -> None:
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        record("Test 3: Gemini Flash returns a non-empty response", False, "no GOOGLE_API_KEY to test with")
        return
    try:
        from google import genai

        # gemini-1.5-flash (per CLAUDE.md) has been retired by Google; using
        # gemini-2.5-flash until CLAUDE.md is updated.
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents="Respond with exactly one sentence confirming you are working.",
        )
        text = (response.text or "").strip()
        record("Test 3: Gemini Flash returns a non-empty response", bool(text), "Gemini returned an empty response")
    except Exception as exc:
        record("Test 3: Gemini Flash returns a non-empty response", False, f"Gemini call raised: {exc}")


def test_groq_call() -> None:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        record("Test 4: Groq returns a non-empty response", False, "no GROQ_API_KEY to test with")
        return
    try:
        from groq import Groq

        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[{"role": "user", "content": "Respond with exactly one sentence confirming you are working."}],
        )
        text = (response.choices[0].message.content or "").strip()
        record("Test 4: Groq returns a non-empty response", bool(text), "Groq returned an empty response")
    except Exception as exc:
        record("Test 4: Groq returns a non-empty response", False, f"Groq call raised: {exc}")


def test_env_in_gitignore() -> None:
    gitignore_path = REPO_ROOT / ".gitignore"
    if not gitignore_path.exists():
        record("Test 5: .env is listed in .gitignore", False, ".gitignore does not exist")
        return
    lines = [line.strip() for line in gitignore_path.read_text().splitlines()]
    record("Test 5: .env is listed in .gitignore", ".env" in lines, ".env not found as an exact entry in .gitignore")


def test_env_not_in_git_history() -> None:
    try:
        result = subprocess.run(
            ["git", "log", "--all", "--", ".env"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        record(
            "Test 6: .env does not exist in git history",
            result.stdout.strip() == "",
            f".env found in git history: {result.stdout.strip()}",
        )
    except subprocess.CalledProcessError as exc:
        record("Test 6: .env does not exist in git history", False, f"git log failed: {exc.stderr}")


def main() -> None:
    test_google_api_key_set()
    test_groq_api_key_set()
    test_gemini_call()
    test_groq_call()
    test_env_in_gitignore()
    test_env_not_in_git_history()

    passed = sum(results)
    total = len(results)
    print(f"\n{passed}/{total} tests passed")

    if passed != total:
        sys.exit(1)


if __name__ == "__main__":
    main()
