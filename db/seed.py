"""
Seed script — loads extracted JSON into ChromaDB and Neo4j.
Run once after extraction. Safe to re-run (skips duplicates).
Usage: uv run db/seed.py
"""

import json
import sys
from pathlib import Path

# Running this script directly (`uv run db/seed.py`) puts db/ on sys.path,
# not the repo root, which breaks the `from db.xxx import ...` absolute
# imports used throughout this package. Add the repo root explicitly.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db import chroma_store, neo4j_store
from db.constants import (
    CONTRADICTION_CONFIDENCE_THRESHOLD,
    DEFAULT_DOMAIN,
    NODE_BELIEF,
    NODE_EXPERIENCE,
    NODE_PERSON,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
TUPLES_PATH = REPO_ROOT / "extraction" / "extracted" / "tuples.json"
PROFILES_PATH = REPO_ROOT / "extraction" / "extracted" / "profiles.json"


def load_json(path: Path) -> list:
    """Load and parse a required JSON file, failing loudly if missing or malformed."""
    if not path.exists():
        raise RuntimeError(f"Required file not found: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Could not parse {path} as JSON: {exc}") from exc


def main() -> None:
    print("== Stage 3 seed ==")

    print("\n[1/9] Loading extracted JSON...")
    tuples = load_json(TUPLES_PATH)
    profiles = load_json(PROFILES_PATH)
    print(f"  {len(tuples)} tuples, {len(profiles)} profiles loaded")

    print("\n[2/9] Initializing ChromaDB...")
    chroma_client = chroma_store.get_client()
    collection = chroma_store.get_collection(chroma_client)

    print("\n[3/9] Initializing Neo4j...")
    driver = neo4j_store.get_driver()

    contradictions = []
    persons_count = experiences_count = beliefs_count = 0

    try:
        print("\n[4/9] Creating Neo4j constraints...")
        neo4j_store.create_constraints(driver)

        print("\n[5/9] Creating Domain node...")
        neo4j_store.create_domain_node(driver, DEFAULT_DOMAIN)

        print("\n[6/9] Creating Person and Belief nodes...")
        for profile in profiles:
            neo4j_store.create_person_node(driver, profile)
            neo4j_store.create_belief_nodes(driver, profile)

        print("\n[7/9] Creating Experience and Outcome nodes...")
        for t in tuples:
            neo4j_store.create_experience_node(driver, t)

        print("\n[8/9] Adding tuples to ChromaDB...")
        chroma_added = chroma_store.add_tuples(collection, tuples)
        print(f"  {chroma_added} tuples added")

        pairs = neo4j_store.get_contradiction_pairs(profiles)
        print(
            "\n[9/9] Generating CONTRADICTS edges via Groq "
            f"({len(pairs)} cross-person belief pairs, "
            "1s delay between calls — this takes a while)..."
        )
        contradictions = neo4j_store.generate_contradictions(driver, profiles, DEFAULT_DOMAIN)
        neo4j_store.create_contradiction_edges(driver, contradictions)

        with driver.session() as session:
            persons_count = session.run(f"MATCH (p:{NODE_PERSON}) RETURN count(p) AS n").single()["n"]
            experiences_count = session.run(
                f"MATCH (e:{NODE_EXPERIENCE}) RETURN count(e) AS n"
            ).single()["n"]
            beliefs_count = session.run(f"MATCH (b:{NODE_BELIEF}) RETURN count(b) AS n").single()["n"]
    finally:
        driver.close()

    evaluated = len(pairs)
    edges_created = len(contradictions)
    edges_skipped = evaluated - edges_created

    print("\n--- Final report ---")
    print(f"Persons created: {persons_count}")
    print(f"Experiences created: {experiences_count}")
    print(f"Beliefs created: {beliefs_count}")
    print(f"ChromaDB tuples added: {chroma_added}")
    print(f"CONTRADICTS edges evaluated: {evaluated}")
    print(f"CONTRADICTS edges created: {edges_created} (above threshold {CONTRADICTION_CONFIDENCE_THRESHOLD})")
    print(f"CONTRADICTS edges skipped: {edges_skipped} (below threshold)")
    print("See db/logs/contradictions.log for full details")


if __name__ == "__main__":
    main()
