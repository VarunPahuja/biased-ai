"""
Stage 3 automated test suite.

Verifies that ChromaDB and Neo4j are correctly seeded per db/seed.py:
collection counts, similarity search behavior, metadata filtering, graph
node/edge counts, and CONTRADICTS edge properties. Assumes db/seed.py has
already been run successfully — this script only reads, it does not seed.

Run with: uv run eval/test_stage_3.py
"""

import json
import sys
from pathlib import Path

# Running this script directly (`uv run eval/test_stage_3.py`) puts eval/ on
# sys.path, not the repo root, which breaks the `from db.xxx import ...`
# absolute imports used throughout the db package. Add the repo root explicitly.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db import chroma_store, neo4j_store
from db.constants import (
    DEFAULT_DOMAIN,
    NODE_BELIEF,
    NODE_DOMAIN,
    NODE_EXPERIENCE,
    NODE_PERSON,
    REL_CONTRADICTS,
    REL_HOLDS,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
PROFILES_PATH = REPO_ROOT / "extraction" / "extracted" / "profiles.json"

EXPECTED_TUPLE_COUNT = 86
EXPECTED_PERSON_COUNT = 8
MIN_BELIEF_COUNT = 16
MIN_CONTRADICTS_EDGES = 3

required_failures = 0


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


def test_chroma_collection_count(collection) -> bool:
    count = collection.count()
    return record(
        "Test 1: ChromaDB collection exists and has 86 documents",
        count == EXPECTED_TUPLE_COUNT,
        f"found {count} documents",
    )


def test_chroma_similarity_search(collection) -> bool:
    results = chroma_store.similarity_search(collection, "should I raise funding", n=20)
    close_results = [r for r in results if r["distance"] < 1.5]
    passed = len(close_results) >= 5
    return record(
        "Test 2: similarity search for 'should I raise funding' returns >= 5 results with distance < 1.5",
        passed,
        f"{len(close_results)}/{len(results)} results had distance < 1.5",
    )


def test_chroma_person_filter(collection) -> bool:
    results = chroma_store.similarity_search(
        collection, "founder decisions", n=20, filters={"person_id": "paul_graham"}
    )
    person_ids = {r["metadata"]["person_id"] for r in results}
    passed = len(results) > 0 and person_ids == {"paul_graham"}
    return record(
        "Test 3: metadata filter by person_id='paul_graham' returns only Graham tuples",
        passed,
        f"got {len(results)} results, person_ids: {person_ids}",
    )


def test_chroma_broad_query_diversity(collection) -> bool:
    results = chroma_store.similarity_search(collection, "founder decision", n=20)
    distinct_people = {r["metadata"]["person_id"] for r in results}
    passed = len(distinct_people) >= 3
    return record(
        "Test 4: broad query returns tuples from at least 3 different people",
        passed,
        f"got {len(distinct_people)} distinct people: {distinct_people}",
    )


def test_neo4j_person_count(driver) -> bool:
    with driver.session() as session:
        count = session.run(f"MATCH (p:{NODE_PERSON}) RETURN count(p) AS n").single()["n"]
    return record("Test 5: Neo4j Person nodes — exactly 8 exist", count == EXPECTED_PERSON_COUNT, f"found {count}")


def test_neo4j_experience_count(driver) -> bool:
    with driver.session() as session:
        count = session.run(f"MATCH (e:{NODE_EXPERIENCE}) RETURN count(e) AS n").single()["n"]
    return record(
        "Test 6: Neo4j Experience nodes — exactly 86 exist", count == EXPECTED_TUPLE_COUNT, f"found {count}"
    )


def test_neo4j_belief_count(driver) -> bool:
    with driver.session() as session:
        count = session.run(f"MATCH (b:{NODE_BELIEF}) RETURN count(b) AS n").single()["n"]
    return record(
        "Test 7: Neo4j Belief nodes — at least 16 exist (2+ per person)", count >= MIN_BELIEF_COUNT, f"found {count}"
    )


def test_neo4j_domain_node(driver) -> bool:
    with driver.session() as session:
        result = session.run(
            f"MATCH (d:{NODE_DOMAIN} {{name: $domain}}) RETURN d.name AS name", domain=DEFAULT_DOMAIN
        ).single()
    passed = result is not None and result["name"] == DEFAULT_DOMAIN
    return record(
        f'Test 8: Neo4j Domain node exists with name "{DEFAULT_DOMAIN}"',
        passed,
        "" if passed else "no matching Domain node found",
    )


def test_neo4j_contradicts_count(driver) -> bool:
    with driver.session() as session:
        count = session.run(f"MATCH ()-[r:{REL_CONTRADICTS}]->() RETURN count(r) AS n").single()["n"]
    return record(
        "Test 9: Neo4j CONTRADICTS edges exist — at least 3", count >= MIN_CONTRADICTS_EDGES, f"found {count}"
    )


def test_neo4j_contradicts_properties(driver) -> bool:
    with driver.session() as session:
        result = session.run(
            f"MATCH ()-[r:{REL_CONTRADICTS}]->() RETURN r.weight AS weight, r.domain AS domain LIMIT 1"
        ).single()
    passed = result is not None and result["weight"] is not None and result["domain"] is not None
    return record(
        "Test 10: Neo4j CONTRADICTS edges have weight and domain properties",
        passed,
        "" if passed else "no CONTRADICTS edge found, or missing weight/domain",
    )


def test_get_contradicting_beliefs(driver, profiles: list) -> bool:
    name = "Test 11: get_contradicting_beliefs returns results for a known pieter_levels belief"
    levels_profile = next((p for p in profiles if p["person_id"] == "pieter_levels"), None)
    if levels_profile is None:
        return record(name, False, "pieter_levels profile not found in profiles.json")

    candidate_beliefs = levels_profile.get("core_beliefs", []) + levels_profile.get("anti_beliefs", [])
    for belief_text in candidate_beliefs:
        results = neo4j_store.get_contradicting_beliefs(driver, belief_text, DEFAULT_DOMAIN)
        if results:
            return record(name, True, f"belief {belief_text!r} contradicts {len(results)} other belief(s)")

    return record(name, False, "no pieter_levels belief has any CONTRADICTS edges")


def test_neo4j_holds_edges(driver) -> bool:
    with driver.session() as session:
        result = session.run(
            f"MATCH (p:{NODE_PERSON}) WHERE NOT (p)-[:{REL_HOLDS}]->(:{NODE_BELIEF}) "
            "RETURN p.person_id AS person_id"
        )
        persons_without_beliefs = [r["person_id"] for r in result]
    passed = len(persons_without_beliefs) == 0
    return record(
        "Test 12: Neo4j HOLDS edges connect all persons to their beliefs",
        passed,
        f"persons with no HOLDS edges: {persons_without_beliefs}" if persons_without_beliefs else "",
    )


def main() -> None:
    print("== Stage 3 automated tests ==\n")

    profiles = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))

    chroma_client = chroma_store.get_client()
    collection = chroma_store.get_collection(chroma_client)
    driver = neo4j_store.get_driver()

    results = []
    try:
        results.append(test_chroma_collection_count(collection))
        results.append(test_chroma_similarity_search(collection))
        results.append(test_chroma_person_filter(collection))
        results.append(test_chroma_broad_query_diversity(collection))
        results.append(test_neo4j_person_count(driver))
        results.append(test_neo4j_experience_count(driver))
        results.append(test_neo4j_belief_count(driver))
        results.append(test_neo4j_domain_node(driver))
        results.append(test_neo4j_contradicts_count(driver))
        results.append(test_neo4j_contradicts_properties(driver))
        results.append(test_get_contradicting_beliefs(driver, profiles))
        results.append(test_neo4j_holds_edges(driver))
    finally:
        driver.close()

    passed_count = sum(1 for r in results if r)
    print("\n--- Summary ---")
    print(f"{passed_count}/{len(results)} tests passed")

    if required_failures > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
