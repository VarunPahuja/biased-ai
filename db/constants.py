"""Shared string constants for the data layer (ChromaDB + Neo4j).

Every model name, threshold value, collection name, node label, and
relationship type used by db/chroma_store.py, db/neo4j_store.py, and
db/seed.py must be defined here — no hardcoded strings elsewhere.
"""

# ChromaDB
CHROMA_COLLECTION_NAME = "experience_tuples"
CHROMA_PERSIST_PATH = "./chroma_store"

# Neo4j node labels
NODE_DOMAIN = "Domain"
NODE_PERSON = "Person"
NODE_EXPERIENCE = "Experience"
NODE_OUTCOME = "Outcome"
NODE_BELIEF = "Belief"

# Neo4j relationship types
REL_FEATURES = "FEATURES"
REL_CONTAINS = "CONTAINS"
REL_HAD = "HAD"
REL_RESULTED_IN = "RESULTED_IN"
REL_HOLDS = "HOLDS"
REL_CONTRADICTS = "CONTRADICTS"
REL_RESEMBLES = "RESEMBLES"

# Domain
DEFAULT_DOMAIN = "founder decisions"

# Contradiction generation
CONTRADICTION_CONFIDENCE_THRESHOLD = 0.6
MAX_PAIRS_PER_PERSON_PAIR = 3
GROQ_MODEL_CONTRADICTION = "llama-3.1-8b-instant"

# Pipeline runtime (Stage 5+)
GEMINI_MODEL_PIPELINE = "gemini-3.1-flash-lite"
