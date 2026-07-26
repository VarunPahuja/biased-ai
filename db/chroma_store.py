"""ChromaDB operations for experience tuple storage and retrieval."""

import chromadb

from db.constants import CHROMA_COLLECTION_NAME, CHROMA_PERSIST_PATH


def get_client() -> chromadb.Client:
    """Return a PersistentClient rooted at CHROMA_PERSIST_PATH."""
    try:
        return chromadb.PersistentClient(path=CHROMA_PERSIST_PATH)
    except Exception as exc:
        raise RuntimeError(
            f"Failed to create ChromaDB persistent client at '{CHROMA_PERSIST_PATH}': {exc}"
        ) from exc


def get_collection(client: chromadb.Client) -> chromadb.Collection:
    """Get or create the experience tuple collection.

    Uses ChromaDB's default embedding function (local, no external API calls).
    """
    try:
        return client.get_or_create_collection(name=CHROMA_COLLECTION_NAME)
    except Exception as exc:
        raise RuntimeError(
            f"Failed to get or create ChromaDB collection '{CHROMA_COLLECTION_NAME}': {exc}"
        ) from exc


def add_tuples(collection: chromadb.Collection, tuples: list[dict]) -> int:
    """Embed and add experience tuples to the collection.

    Tuples whose tuple_id already exists in the collection are skipped.
    Returns the count of tuples actually added.
    """
    try:
        existing = collection.get(ids=[t["tuple_id"] for t in tuples])
        existing_ids = set(existing["ids"])
    except Exception as exc:
        raise RuntimeError(f"Failed to check existing IDs in ChromaDB collection: {exc}") from exc

    documents = []
    metadatas = []
    ids = []
    for t in tuples:
        if t["tuple_id"] in existing_ids:
            continue
        documents.append(f"{t['situation']} {t['decision_made']} {t['reasoning']}")
        metadatas.append(
            {
                "person_id": t["person_id"],
                "domain": t["domain"],
                "decision_category": t["decision_category"],
                "decision_context": t["decision_context"],
                "stakes": t["stakes"],
                "endeavor_stage": t["stage"],
                "geography": t["geography"],
            }
        )
        ids.append(t["tuple_id"])

    if not ids:
        return 0

    try:
        collection.add(documents=documents, metadatas=metadatas, ids=ids)
    except Exception as exc:
        raise RuntimeError(f"Failed to add tuples to ChromaDB collection: {exc}") from exc

    return len(ids)


def similarity_search(
    collection: chromadb.Collection,
    query: str,
    n: int = 20,
    filters: dict | None = None,
) -> list[dict]:
    """Run a similarity search against the collection, optionally filtered by metadata.

    Returns a list of dicts with: id, document, metadata, distance.
    """
    try:
        results = collection.query(query_texts=[query], n_results=n, where=filters)
    except Exception as exc:
        raise RuntimeError(f"Failed to run similarity search for query {query!r}: {exc}") from exc

    ids = results["ids"][0]
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    return [
        {"id": ids[i], "document": documents[i], "metadata": metadatas[i], "distance": distances[i]}
        for i in range(len(ids))
    ]


def get_by_person(collection: chromadb.Collection, person_id: str) -> list[dict]:
    """Return all tuples for a specific person_id."""
    try:
        results = collection.get(where={"person_id": person_id})
    except Exception as exc:
        raise RuntimeError(f"Failed to fetch tuples for person_id {person_id!r}: {exc}") from exc

    ids = results["ids"]
    documents = results["documents"]
    metadatas = results["metadatas"]

    return [
        {"id": ids[i], "document": documents[i], "metadata": metadatas[i]}
        for i in range(len(ids))
    ]
