"""
Stage 1 automated test suite.

Walks the corpus/ folder for all 8 people and checks that raw source
material meets the quality bar defined in corpus/README.md before the
Stage 2 extraction pipeline is allowed to run against it. This script does
not judge content quality (that's a manual spot-check) — it only checks
structural requirements: file counts, meta file presence/completeness,
word counts, and obvious HTML contamination.

Run with: uv run eval/test_stage_1.py
"""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CORPUS_ROOT = REPO_ROOT / "corpus"

PERSON_IDS = [
    "graham",
    "levels",
    "lu",
    "gascoigne",
    "hashmi",
    "zavadskiy",
    "fishkin",
    "kahl",
]

REQUIRED_META_FIELDS = [
    "person_id",
    "name",
    "source_url",
    "date_published",
    "content_type",
    "word_count",
    "decision_types_present",
    "notes",
]

MIN_WORDS = 500
MIN_FILES_PER_PERSON = 2
MIN_FILES_PER_PERSON_OVERRIDES = {
    "hashmi": 1,
}

required_failures = 0
warnings = 0
person_file_counts: dict[str, int] = {}


def record(name: str, passed: bool, reason: str = "") -> None:
    global required_failures
    status = "PASS" if passed else "FAIL"
    line = f"[{status}] {name}"
    if not passed and reason:
        line += f" - {reason}"
    print(line)
    if not passed:
        required_failures += 1


def record_warning(name: str, reason: str) -> None:
    global warnings
    print(f"[WARN] {name} - {reason}")
    warnings += 1


def validate_meta_fields(meta_path: Path) -> None:
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        record(f"{meta_path.name}: valid JSON", False, f"could not parse meta file: {exc}")
        return

    for field in REQUIRED_META_FIELDS:
        if field not in data:
            record(f"{meta_path.name}: has field '{field}'", False, "field missing")
            continue

        value = data[field]
        if isinstance(value, str):
            ok = value.strip() != ""
        elif isinstance(value, list):
            ok = len(value) > 0
        elif isinstance(value, (int, float)):
            ok = value > 0
        else:
            ok = value is not None

        record(f"{meta_path.name}: field '{field}' is non-empty", ok, f"field '{field}' is empty: {value!r}")


def check_word_count(txt_path: Path) -> None:
    text = txt_path.read_text(encoding="utf-8", errors="replace")
    word_count = len(text.split())
    record(
        f"{txt_path.name}: at least {MIN_WORDS} words",
        word_count >= MIN_WORDS,
        f"only {word_count} words",
    )


def check_html_contamination(txt_path: Path) -> None:
    text = txt_path.read_text(encoding="utf-8", errors="replace")
    if "<" in text and ">" in text:
        record_warning(f"{txt_path.name}: possible HTML contamination", "file contains '<' and '>' characters")


def check_person(person_id: str) -> None:
    person_dir = CORPUS_ROOT / person_id
    if not person_dir.is_dir():
        record(f"{person_id}: corpus subdirectory exists", False, f"{person_dir} does not exist")
        person_file_counts[person_id] = 0
        return

    txt_files = sorted(person_dir.glob("*.txt"))
    person_file_counts[person_id] = len(txt_files)

    min_files = MIN_FILES_PER_PERSON_OVERRIDES.get(person_id, MIN_FILES_PER_PERSON)
    record(
        f"{person_id}: at least {min_files} .txt files",
        len(txt_files) >= min_files,
        f"found {len(txt_files)} .txt file(s)",
    )

    for txt_path in txt_files:
        meta_path = txt_path.with_suffix("").with_suffix(".meta.json")
        record(f"{txt_path.name}: has matching .meta.json", meta_path.exists(), f"expected {meta_path.name}")

        if meta_path.exists():
            validate_meta_fields(meta_path)

        check_word_count(txt_path)
        check_html_contamination(txt_path)


def print_summary() -> None:
    print("\n--- Summary ---")
    total_files = 0
    for person_id in PERSON_IDS:
        count = person_file_counts.get(person_id, 0)
        total_files += count
        print(f"{person_id}: {count} .txt file(s)")
    print(f"Total .txt files across all people: {total_files}")
    print(f"Warnings: {warnings}")
    print(f"Required checks failed: {required_failures}")


def main() -> None:
    for person_id in PERSON_IDS:
        print(f"\n== {person_id} ==")
        check_person(person_id)

    print_summary()

    if required_failures > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
