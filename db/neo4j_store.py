"""Neo4j graph operations for person, belief, and experience nodes."""

import json
import os
import time
from itertools import combinations
from pathlib import Path

import neo4j
from dotenv import load_dotenv
from groq import Groq
from neo4j import GraphDatabase

from db.constants import (
    CONTRADICTION_CONFIDENCE_THRESHOLD,
    DEFAULT_DOMAIN,
    GROQ_MODEL_CONTRADICTION,
    MAX_PAIRS_PER_PERSON_PAIR,
    NODE_BELIEF,
    NODE_DOMAIN,
    NODE_EXPERIENCE,
    NODE_OUTCOME,
    NODE_PERSON,
    REL_CONTAINS,
    REL_CONTRADICTS,
    REL_FEATURES,
    REL_HAD,
    REL_HOLDS,
    REL_RESULTED_IN,
)

load_dotenv()

CONTRADICTIONS_LOG_PATH = Path(__file__).resolve().parent / "logs" / "contradictions.log"

CONTRADICTION_PROMPT_TEMPLATE = """You are evaluating whether two beliefs directly contradict each other. Beliefs contradict if acting on one would conflict with acting on the other in the same situation.

Belief 1 (held by {person1}): {belief1}
Belief 2 (held by {person2}): {belief2}

Do these beliefs directly contradict each other?

Return ONLY valid JSON, no other text:
{{"contradicts": true or false, "confidence": 0.0 to 1.0, "reason": "one sentence explanation"}}

Confidence guide:
0.9-1.0: direct logical contradiction (one says always do X, other says never do X)
0.7-0.8: strong practical conflict (following one makes following the other very difficult)
0.5-0.6: tension but not full contradiction (different emphasis, not mutually exclusive)
Below 0.5: not a contradiction"""


def get_driver() -> neo4j.Driver:
    """Return an authenticated Neo4j driver, verifying connectivity immediately."""
    uri = os.getenv("NEO4J_URI")
    user = os.getenv("NEO4J_USER")
    password = os.getenv("NEO4J_PASSWORD")
    try:
        driver = GraphDatabase.driver(uri, auth=(user, password))
        driver.verify_connectivity()
        return driver
    except Exception as exc:
        raise RuntimeError(
            f"Failed to connect to Neo4j at {uri!r}: {exc}. Check NEO4J_URI, "
            "NEO4J_USER, and NEO4J_PASSWORD in .env and that Neo4j is running."
        ) from exc


def create_constraints(driver: neo4j.Driver) -> None:
    """Create uniqueness constraints for Person, Experience, Belief, and Domain nodes."""
    statements = [
        f"CREATE CONSTRAINT person_id_unique IF NOT EXISTS "
        f"FOR (p:{NODE_PERSON}) REQUIRE p.person_id IS UNIQUE",
        f"CREATE CONSTRAINT experience_tuple_id_unique IF NOT EXISTS "
        f"FOR (e:{NODE_EXPERIENCE}) REQUIRE e.tuple_id IS UNIQUE",
        f"CREATE CONSTRAINT belief_text_domain_unique IF NOT EXISTS "
        f"FOR (b:{NODE_BELIEF}) REQUIRE (b.text, b.domain) IS UNIQUE",
        f"CREATE CONSTRAINT domain_name_unique IF NOT EXISTS "
        f"FOR (d:{NODE_DOMAIN}) REQUIRE d.name IS UNIQUE",
    ]
    try:
        with driver.session() as session:
            for statement in statements:
                session.run(statement)
    except Exception as exc:
        raise RuntimeError(f"Failed to create Neo4j constraints: {exc}") from exc


def create_domain_node(driver: neo4j.Driver, domain: str) -> None:
    """Create a Domain node if it does not already exist."""
    try:
        with driver.session() as session:
            session.run(f"MERGE (d:{NODE_DOMAIN} {{name: $domain}})", domain=domain)
    except Exception as exc:
        raise RuntimeError(f"Failed to create Domain node {domain!r}: {exc}") from exc


def create_person_node(driver: neo4j.Driver, profile: dict) -> None:
    """Create a Person node from a personality profile and link it to its Domain via FEATURES."""
    domain = profile.get("domain", DEFAULT_DOMAIN)
    query = f"""
    MATCH (d:{NODE_DOMAIN} {{name: $domain}})
    MERGE (p:{NODE_PERSON} {{person_id: $person_id}})
    SET p += $properties
    MERGE (d)-[:{REL_FEATURES}]->(p)
    """
    try:
        with driver.session() as session:
            session.run(
                query,
                domain=domain,
                person_id=profile["person_id"],
                properties=profile,
            )
    except Exception as exc:
        raise RuntimeError(
            f"Failed to create Person node for {profile.get('person_id')!r}: {exc}"
        ) from exc


def create_belief_nodes(driver: neo4j.Driver, profile: dict) -> None:
    """Create Belief nodes for a person's core_beliefs and anti_beliefs, linked via HOLDS.

    Each Belief node is tagged with belief_type: "core" or "anti".
    """
    domain = profile.get("domain", DEFAULT_DOMAIN)
    person_id = profile["person_id"]
    query = f"""
    MATCH (p:{NODE_PERSON} {{person_id: $person_id}})
    MERGE (b:{NODE_BELIEF} {{text: $text, domain: $domain}})
    SET b.belief_type = $belief_type
    MERGE (p)-[:{REL_HOLDS}]->(b)
    """
    try:
        with driver.session() as session:
            for text in profile.get("core_beliefs", []):
                session.run(query, person_id=person_id, text=text, domain=domain, belief_type="core")
            for text in profile.get("anti_beliefs", []):
                session.run(query, person_id=person_id, text=text, domain=domain, belief_type="anti")
    except Exception as exc:
        raise RuntimeError(f"Failed to create Belief nodes for {person_id!r}: {exc}") from exc


def create_experience_node(driver: neo4j.Driver, tuple: dict) -> None:
    """Create an Experience node from a decision tuple, its Outcome node, and connecting edges."""
    domain = tuple.get("domain", DEFAULT_DOMAIN)
    query = f"""
    MATCH (p:{NODE_PERSON} {{person_id: $person_id}})
    MATCH (d:{NODE_DOMAIN} {{name: $domain}})
    MERGE (e:{NODE_EXPERIENCE} {{tuple_id: $tuple_id}})
    SET e += $properties
    MERGE (p)-[:{REL_HAD}]->(e)
    MERGE (d)-[:{REL_CONTAINS}]->(e)
    MERGE (o:{NODE_OUTCOME} {{tuple_id: $tuple_id}})
    SET o.text = $outcome_text
    MERGE (e)-[:{REL_RESULTED_IN}]->(o)
    """
    try:
        with driver.session() as session:
            session.run(
                query,
                person_id=tuple["person_id"],
                domain=domain,
                tuple_id=tuple["tuple_id"],
                properties=tuple,
                outcome_text=tuple.get("outcome", ""),
            )
    except Exception as exc:
        raise RuntimeError(
            f"Failed to create Experience node for {tuple.get('tuple_id')!r}: {exc}"
        ) from exc


def _parse_contradiction_response(text: str) -> dict:
    """Parse a Gemini contradiction-check response, tolerating markdown code fences."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Could not parse contradiction response as JSON: {text!r} ({exc})") from exc


def _select_capped_pairs(
    all_pairs: list[tuple[str, str, str, str]],
) -> list[tuple[str, str, str, str]]:
    """Cap cross-person belief pairs to at most MAX_PAIRS_PER_PERSON_PAIR per person-pair.

    Beliefs are compared in original corpus order, so within a given
    (person1, person2) group, person1's beliefs already appear in profile
    order. For each of person1's beliefs (up to the cap, or all of them if
    fewer than the cap exist), this pairs it with the longest belief text
    from person2 — longer beliefs tend to be more specific and more likely
    to surface a real contradiction.
    """
    grouped: dict[tuple[str, str], list[tuple[str, str, str, str]]] = {}
    for p1, b1, p2, b2 in all_pairs:
        grouped.setdefault((p1, p2), []).append((p1, b1, p2, b2))

    selected: list[tuple[str, str, str, str]] = []
    for (p1, p2), group in grouped.items():
        seen_b1: list[str] = []
        for _, b1, _, _ in group:
            if b1 not in seen_b1:
                seen_b1.append(b1)

        for b1 in seen_b1[:MAX_PAIRS_PER_PERSON_PAIR]:
            candidates_b2 = [b2 for _, gb1, _, b2 in group if gb1 == b1]
            longest_b2 = max(candidates_b2, key=len)
            selected.append((p1, b1, p2, longest_b2))

    return selected


def get_contradiction_pairs(profiles: list[dict]) -> list[tuple[str, str, str, str]]:
    """Build the capped list of cross-person belief pairs generate_contradictions evaluates.

    Exposed as a standalone function so callers (e.g. db/seed.py's progress
    and report output) can get an accurate pair count without re-deriving
    pairing/capping logic themselves — that duplication is what went stale
    and printed "1792 pairs" after the cap was introduced.
    """
    beliefs = []
    for profile in profiles:
        person_id = profile["person_id"]
        for text in profile.get("core_beliefs", []):
            beliefs.append((person_id, text))
        for text in profile.get("anti_beliefs", []):
            beliefs.append((person_id, text))

    all_pairs = [
        (p1, b1, p2, b2)
        for (p1, b1), (p2, b2) in combinations(beliefs, 2)
        if p1 != p2
    ]
    return _select_capped_pairs(all_pairs)


def generate_contradictions(driver: neo4j.Driver, profiles: list[dict], domain: str) -> list[dict]:
    """Pairwise-compare a capped selection of beliefs across different people via Groq.

    Full cross-person belief pairing is O(n^2) and produced ~1800 pairs
    across the 8-person corpus. Pairs are capped to MAX_PAIRS_PER_PERSON_PAIR
    per person-pair (see _select_capped_pairs) so every person-pair is still
    evaluated, rather than a flat global cap that could randomly drop
    required pairs like Graham-vs-Levels on VC funding. Uses Groq
    (llama-3.1-8b-instant) rather than Gemini because Gemini's free tier
    caps at 20 generate_content calls per day — exhausted after 22 of the 84
    capped pairs on the first run. See ADR-12.

    Logs every evaluated pair (created or skipped) to db/logs/contradictions.log,
    overwriting any previous run's log.
    Returns the list of pairs whose contradiction confidence met
    CONTRADICTION_CONFIDENCE_THRESHOLD.
    """
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not set in .env — required for contradiction generation.")

    try:
        client = Groq(api_key=api_key)
    except Exception as exc:
        raise RuntimeError(f"Failed to initialize Groq client: {exc}") from exc

    pairs = get_contradiction_pairs(profiles)
    person_pair_count = len({(p1, p2) for p1, _, p2, _ in pairs})

    CONTRADICTIONS_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

    created = []
    with open(CONTRADICTIONS_LOG_PATH, "w", encoding="utf-8") as log_file:
        log_file.write(
            f"Cap: {MAX_PAIRS_PER_PERSON_PAIR} pairs per person-pair | "
            f"Total person-pairs: {person_pair_count} | "
            f"Total pairs evaluated: {len(pairs)}\n"
        )
        log_file.flush()

        for person1, belief1, person2, belief2 in pairs:
            prompt = CONTRADICTION_PROMPT_TEMPLATE.format(
                person1=person1, belief1=belief1, person2=person2, belief2=belief2
            )
            try:
                response = client.chat.completions.create(
                    model=GROQ_MODEL_CONTRADICTION,
                    messages=[{"role": "user", "content": prompt}],
                )
                result = _parse_contradiction_response(response.choices[0].message.content or "")
            except Exception as exc:
                raise RuntimeError(
                    f"Groq contradiction check failed for {belief1!r} vs {belief2!r}: {exc}"
                ) from exc

            contradicts = bool(result.get("contradicts", False))
            confidence = float(result.get("confidence", 0.0))
            reason = result.get("reason", "")

            log_file.write(f"{belief1} | {belief2} | {contradicts} | {confidence} | {reason}\n")
            log_file.flush()

            if contradicts and confidence >= CONTRADICTION_CONFIDENCE_THRESHOLD:
                created.append(
                    {
                        "person1": person1,
                        "belief1": belief1,
                        "person2": person2,
                        "belief2": belief2,
                        "weight": confidence,
                        "domain": domain,
                        "reason": reason,
                    }
                )

            time.sleep(1)

    return created


def create_contradiction_edges(driver: neo4j.Driver, contradictions: list[dict]) -> None:
    """Write CONTRADICTS edges for all generated pairs, using MERGE to avoid duplicates."""
    query = f"""
    MATCH (b1:{NODE_BELIEF} {{text: $belief1, domain: $domain}})
    MATCH (b2:{NODE_BELIEF} {{text: $belief2, domain: $domain}})
    MERGE (b1)-[r:{REL_CONTRADICTS}]->(b2)
    SET r.weight = $weight, r.domain = $domain, r.reason = $reason
    """
    try:
        with driver.session() as session:
            for c in contradictions:
                session.run(
                    query,
                    belief1=c["belief1"],
                    belief2=c["belief2"],
                    domain=c["domain"],
                    weight=c["weight"],
                    reason=c["reason"],
                )
    except Exception as exc:
        raise RuntimeError(f"Failed to create CONTRADICTS edges: {exc}") from exc


def get_all_beliefs(driver: neo4j.Driver, domain: str) -> list[dict]:
    """Return all Belief nodes for a domain with their holder's person_id."""
    query = f"""
    MATCH (p:{NODE_PERSON})-[:{REL_HOLDS}]->(b:{NODE_BELIEF} {{domain: $domain}})
    RETURN b.text AS text, b.belief_type AS belief_type, p.person_id AS person_id
    """
    try:
        with driver.session() as session:
            result = session.run(query, domain=domain)
            return [dict(record) for record in result]
    except Exception as exc:
        raise RuntimeError(f"Failed to fetch beliefs for domain {domain!r}: {exc}") from exc


def get_contradicting_beliefs(driver: neo4j.Driver, belief_text: str, domain: str) -> list[dict]:
    """Return all beliefs that CONTRADICT the given belief, with their person_id and edge weight."""
    query = f"""
    MATCH (b1:{NODE_BELIEF} {{text: $belief_text, domain: $domain}})
    MATCH (b1)-[r:{REL_CONTRADICTS}]-(b2:{NODE_BELIEF})
    MATCH (p:{NODE_PERSON})-[:{REL_HOLDS}]->(b2)
    RETURN b2.text AS text, p.person_id AS person_id, r.weight AS weight
    """
    try:
        with driver.session() as session:
            result = session.run(query, belief_text=belief_text, domain=domain)
            return [dict(record) for record in result]
    except Exception as exc:
        raise RuntimeError(
            f"Failed to fetch contradicting beliefs for {belief_text!r}: {exc}"
        ) from exc
