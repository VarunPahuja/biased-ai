"""Triple retrieval node — runs three retrieval strategies in
parallel and returns deduplicated candidate tuples."""

from concurrent.futures import ThreadPoolExecutor

from db import chroma_store, neo4j_store
from graph.state import PipelineState

SITUATION_SIMILARITY_N = 20
TOP_PERSON_PREFETCH_N = 5
TOP_PERSON_PREFETCH_COUNT = 3
BELIEF_SIMILARITY_TOP_PERSONS = 5
MAX_CANDIDATES = 30

STRATEGY_SITUATION_SIMILARITY = "situation_similarity"
STRATEGY_BELIEF_SIMILARITY = "belief_similarity"
STRATEGY_FORCED_DISAGREEMENT = "forced_disagreement"

STOPWORDS = {
    "a", "an", "the", "i", "to", "of", "and", "or", "in",
    "is", "it", "my", "me", "we", "for", "with", "that",
    "this", "was", "are", "at", "by", "from", "have",
}


def _normalize_result(result: dict, strategy: str) -> dict:
    """Attach tuple_id and retrieval_strategy fields to a raw store result."""
    result = dict(result)
    result["tuple_id"] = result.get("id") or result.get("tuple_id")
    result.setdefault("distance", None)
    result["retrieval_strategy"] = strategy
    return result


def _get_top_person_ids(
    collection, query_text: str, domain: str, n: int = TOP_PERSON_PREFETCH_N
) -> list[str]:
    """Cheap pre-fetch: top 3 unique person_ids by situation similarity.

    Not Strategy 1 itself — a small n=5 query run synchronously before the
    parallel block so Strategy 3 has real person_ids to find contradictions
    for, without creating a data dependency between the parallel strategies.
    """
    try:
        results = chroma_store.similarity_search(
            collection, query_text, n=n, filters={"domain": domain}
        )
    except Exception as exc:
        print(f"Pre-fetch of top person_ids failed: {exc}")
        return []

    seen: list[str] = []
    for r in results:
        person_id = r["metadata"].get("person_id")
        if person_id and person_id not in seen:
            seen.append(person_id)
    return seen[:TOP_PERSON_PREFETCH_COUNT]


def _strategy_situation_similarity(collection, query_text: str, domain: str) -> list[dict]:
    """Strategy 1: ChromaDB vector similarity search on the user's situation."""
    try:
        results = chroma_store.similarity_search(
            collection, query_text, n=SITUATION_SIMILARITY_N, filters={"domain": domain}
        )
        return [_normalize_result(r, STRATEGY_SITUATION_SIMILARITY) for r in results]
    except Exception as exc:
        print(f"Strategy {STRATEGY_SITUATION_SIMILARITY} failed: {exc}")
        return []


def _keyword_overlap(text1: str, text2: str) -> float:
    """Jaccard overlap between two texts' non-stopword lowercase tokens."""
    words1 = set(text1.lower().split()) - STOPWORDS
    words2 = set(text2.lower().split()) - STOPWORDS
    if not words1 or not words2:
        return 0.0
    return len(words1 & words2) / len(words1 | words2)


def _strategy_belief_similarity(driver, collection, query_text: str, domain: str) -> list[dict]:
    """Strategy 2: rank people by keyword overlap between their beliefs and the
    user's situation, then return tuples from the top 5 matching people."""
    try:
        beliefs = neo4j_store.get_all_beliefs(driver, domain)

        best_score_by_person: dict[str, float] = {}
        for belief in beliefs:
            score = _keyword_overlap(query_text, belief["text"])
            person_id = belief["person_id"]
            if score > best_score_by_person.get(person_id, -1.0):
                best_score_by_person[person_id] = score

        top_person_ids = sorted(
            best_score_by_person, key=lambda pid: best_score_by_person[pid], reverse=True
        )[:BELIEF_SIMILARITY_TOP_PERSONS]

        results = []
        for person_id in top_person_ids:
            results.extend(chroma_store.get_by_person(collection, person_id))
        return [_normalize_result(r, STRATEGY_BELIEF_SIMILARITY) for r in results]
    except Exception as exc:
        print(f"Strategy {STRATEGY_BELIEF_SIMILARITY} failed: {exc}")
        return []


def _strategy_forced_disagreement(
    driver, collection, top_person_ids: list[str], domain: str
) -> list[dict]:
    """Strategy 3: for each of the pre-fetched top-similarity person_ids, find
    people whose beliefs CONTRADICT theirs, and return those people's tuples."""
    try:
        if not top_person_ids:
            return []

        beliefs = neo4j_store.get_all_beliefs(driver, domain)

        contradicting_person_ids: list[str] = []
        for person_id in top_person_ids:
            person_beliefs = [b["text"] for b in beliefs if b["person_id"] == person_id]
            for belief_text in person_beliefs:
                contradictions = neo4j_store.get_contradicting_beliefs(driver, belief_text, domain)
                for c in contradictions:
                    contradicting_person_id = c["person_id"]
                    if contradicting_person_id not in contradicting_person_ids:
                        contradicting_person_ids.append(contradicting_person_id)

        results = []
        for person_id in contradicting_person_ids:
            results.extend(chroma_store.get_by_person(collection, person_id))
        return [_normalize_result(r, STRATEGY_FORCED_DISAGREEMENT) for r in results]
    except Exception as exc:
        print(f"Strategy {STRATEGY_FORCED_DISAGREEMENT} failed: {exc}")
        return []


def _round_robin_merge(
    results_1: list[dict],
    results_2: list[dict],
    results_3: list[dict],
    cap: int = MAX_CANDIDATES,
) -> list[dict]:
    """
    Interleave results from three strategies in round-robin order.

    Takes one from strategy 1, one from strategy 2, one from
    strategy 3, repeating until cap is reached or all lists
    are exhausted. Deduplicates by tuple_id, keeping first
    occurrence. Guarantees all three strategies contribute to
    the output as long as each returns at least 1 result.
    """
    seen_ids = set()
    merged = []
    iters = [iter(results_1), iter(results_2), iter(results_3)]
    active = [True, True, True]

    while any(active) and len(merged) < cap:
        for i, it in enumerate(iters):
            if not active[i]:
                continue
            try:
                candidate = next(it)
                tid = candidate.get("id") or candidate.get("tuple_id")
                if tid and tid not in seen_ids:
                    seen_ids.add(tid)
                    merged.append(candidate)
            except StopIteration:
                active[i] = False
            if len(merged) >= cap:
                break

    return merged


def triple_retrieval(state: PipelineState) -> dict:
    """
    LangGraph node: runs three retrieval strategies in parallel.

    Pre-fetches the top 3 similar person_ids synchronously (n=5, ~20ms),
    then runs situation similarity, belief similarity, and forced
    disagreement concurrently via ThreadPoolExecutor — none of the three
    depend on each other's output, so they can run fully in parallel.

    Reads:  state["extracted_context"], state["domain"]
    Writes: state["retrieved_candidates"], state["error"] (on failure)
    """
    extracted_context = state.get("extracted_context")
    if not extracted_context or "situation" not in extracted_context:
        return {"error": "triple_retrieval: no extracted_context"}

    query_text = extracted_context["situation"]
    domain = state["domain"]

    try:
        client = chroma_store.get_client()
        collection = chroma_store.get_collection(client)
    except Exception as exc:
        return {"error": f"triple_retrieval: failed to initialize ChromaDB: {exc}"}

    try:
        driver = neo4j_store.get_driver()
    except Exception as exc:
        return {"error": f"triple_retrieval: failed to initialize Neo4j: {exc}"}

    try:
        top_person_ids = _get_top_person_ids(collection, query_text, domain)

        with ThreadPoolExecutor(max_workers=3) as executor:
            future_situation = executor.submit(
                _strategy_situation_similarity, collection, query_text, domain
            )
            future_belief = executor.submit(
                _strategy_belief_similarity, driver, collection, query_text, domain
            )
            future_disagreement = executor.submit(
                _strategy_forced_disagreement, driver, collection, top_person_ids, domain
            )

            results_situation = future_situation.result()
            results_belief = future_belief.result()
            results_disagreement = future_disagreement.result()
    finally:
        driver.close()

    if not results_situation and not results_belief and not results_disagreement:
        return {"retrieved_candidates": [], "error": "triple_retrieval: all strategies failed"}

    merged = _round_robin_merge(results_situation, results_belief, results_disagreement, cap=MAX_CANDIDATES)

    return {"retrieved_candidates": merged}
