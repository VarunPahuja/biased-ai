# LOG.md

> A running log of every meaningful action taken on this project, organized by stage.
>
> How to use this file:
> - Append one line per entry under the relevant stage's H2 heading, in chronological order
> - Never edit or delete a past entry — if something changes, add a new entry noting the change
> - Entry format: `[date placeholder] | action | outcome | notes`
> - When an entry reflects an architectural decision, reference the ADR number from CLAUDE.md in the notes column

---

## Stage 0 — Project foundation

[11 July 2025] | created CLAUDE.md | complete | initial project spec locked
[11 July 2025] | created STACK.md | complete | dependency list pre-filled, versions TBD
[11 July 2025] | created LOG.md | complete | log initialized
[11 July 2026] | initialised git branches | complete | main already existed; created dev branch from main and switched to it
[11 July 2026] | installed uv | complete | uv was not present on the machine; installed via `pip install uv` since it is required by CLAUDE.md's toolchain
[11 July 2026] | created pyproject.toml | complete | via `uv init` + `uv add`; Python 3.11+, all 10 required deps plus groq (needed for hello_groq.py per task note)
[11 July 2026] | created .gitignore entries | complete | .gitignore already existed from earlier setup; added missing chroma_store/ and extraction/extracted/*.json entries rather than overwriting
[11 July 2026] | created .env.example | complete | placeholders match CLAUDE.md env var block exactly
[11 July 2026] | created hello_gemini.py | complete | verified working end-to-end; see blocker note below re: model name
[11 July 2026] | created hello_groq.py | complete | verified working end-to-end with llama-3.1-8b-instant
[11 July 2026] | created eval/test_stage_0.py | complete | 6/6 automated tests passed
[11 July 2026] | created remaining folder structure | complete | added .gitkeep to corpus/{lu,gascoigne,hashmi,zavadskiy,fishkin,kahl}, extraction/prompts/, ui/src/components/; corpus/graham, corpus/levels, ui/, extraction/extracted/ already existed from earlier session
[11 July 2026] | updated STACK.md | complete | filled Python version, package versions, stage-introduced=0, Gemini/Groq status set to configured
[11 July 2026] | migrated google-generativeai to google-genai | complete | swapped dependency in pyproject.toml via uv remove/uv add, updated hello_gemini.py and eval/test_stage_0.py to use google.genai Client pattern, ran uv sync, re-verified hello_gemini.py and 6/6 test_stage_0.py tests pass with no deprecation warnings
[11 July 2026] | removed stray venv/ folder | complete | leftover pip-based venv from before uv was adopted; confirmed untracked and gitignored before deleting; confirmed uv run works correctly with only .venv present

---

## Stage 1 — Corpus collection

[2026-07-11] | created corpus/README.md | complete | quality bar and meta schema defined
[2026-07-11] | created corpus/meta_template.json | complete | copy-paste template for meta files
[2026-07-11] | created eval/test_stage_1.py | complete | automated checks for file count, meta presence, word count, HTML detection

---

[2026-07-24] | fetched 15/19 corpus files via fetch_corpus.py | complete | 4 blocked by 403 (Zavadskiy x2, Fishkin x2) — fetched manually
[2026-07-24] | manually fetched 4 blocked URLs | complete | Zavadskiy and Fishkin pieces copy-pasted from browser
[2026-07-24] | replaced Levels bootstrapped post (270 words) with Lex Fridman transcript | complete | full transcript saved as levels_lex_fridman_transcript.txt
[2026-07-24] | replaced fabricated Hashmi CSCult text with real post | complete | verified against source — contains Ritik, CodeChef chapter, shutdown announcement
[2026-07-24] | created 18 .meta.json files | complete | one per corpus file, word counts filled from actual text
[2026-07-24] | hashmi accepted as single-source | complete | no second post with decision-narrative density on his Medium; test_stage_1.py updated to require min 1 file for hashmi
[2026-07-24] | eval/test_stage_1.py passing | complete | 0 required failures, 1 warn (HTML characters in hashmi file — angle brackets in text, not actual tags)

---

## Stage 2 — Extraction pipeline

[2026-07-24] | performed extraction natively via Claude Code | complete | 86 tuples across 8 people, all passing schema and verbatim checks
[2026-07-24] | tuple counts: graham 5, levels 21, lu 10, gascoigne 18, hashmi 5, zavadskiy 10, fishkin 9, kahl 8 | complete | graham and hashmi below DoD minimum — source material limit not conservatism
[2026-07-24] | 8 personality profiles extracted | complete | all passing field validation, beliefs are specific and person-distinct
[2026-07-24] | verbatim source_excerpt check passed | complete | 3 punctuation mismatches caught and fixed, zero fabricated excerpts
[2026-07-24] | wrote extraction/validate.py | complete | 86/86 tuples valid, 8/8 profiles valid
[2026-07-24] | 86 tuples below CLAUDE.md 120-tuple minimum | noted | driven by thin source material for graham/hashmi/kahl — decision to accept rather than force low-quality tuples

---

## Pre-Stage 3 architectural changes (2026-07-24)

[2026-07-24] | architectural review completed | complete | score 7/10 — one blocking schema issue, three graph schema issues, four transferability dimensions missing
[2026-07-24] | replaced decision_type with decision_category + decision_context in all 86 tuples | complete | ADR-6
[2026-07-24] | added Domain node and domain-scoped CONTRADICTS edges to graph schema in CLAUDE.md | complete | ADR-7
[2026-07-24] | renamed Decision→Experience, MADE→HAD, LED_TO→RESULTED_IN, SIMILAR_TO→RESEMBLES in CLAUDE.md | complete | ADR-8
[2026-07-24] | added four universal transferability dimensions to CLAUDE.md for Stage 5 | complete | ADR-9
[2026-07-24] | updated tuple_extraction.txt prompt with new schema and real-decision definition | complete | domain-agnostic prompt now works for any expert corpus
[2026-07-24] | documented ADR-6 through ADR-10 in CLAUDE.md | complete |
[2026-07-24] | updated extraction/validate.py for new schema | complete | now checks decision_category and decision_context instead of decision_type
[2026-07-24] | updated decision_types_present in all corpus .meta.json files | complete | migrated to universal taxonomy matching tuple schema

---

## Stage 3 — Data layer (ChromaDB + Neo4j)

[2026-07-24] | wrote db/constants.py | complete | all string constants centralised
[2026-07-24] | wrote db/chroma_store.py | complete | smoke tested against throwaway collection
[2026-07-24] | wrote db/neo4j_store.py | complete | syntax verified, imports clean
[2026-07-24] | wrote db/seed.py | complete | sys.path fix applied for uv run compatibility
[2026-07-24] | wrote eval/test_stage_3.py | complete | 12 tests, syntax verified
[2026-07-24] | added MAX_PAIRS_PER_PERSON_PAIR=3 per-person-pair cap | complete | 84 pairs evaluated, all 28 person-pairs covered, runtime under 2 minutes (ADR-11)
[2026-07-24] | removed MAX_BELIEF_PAIRS global cap | complete | replaced by per-person-pair cap
[2026-07-24] | ran seed.py successfully | complete | 86 experiences, 8 persons, 64 beliefs, 48 CONTRADICTS edges created (57% contradiction rate)
[2026-07-24] | switched contradiction generation to Groq | complete | Gemini free tier exhausted at 20/day; ADR-12
[2026-07-24] | deleted stray null person_id Neo4j node | complete | leftover from earlier testing, not from seed.py
[2026-07-24] | eval/test_stage_3.py passing | complete | 12/12 tests passed including CONTRADICTS edges, Person/Experience/Belief counts, similarity search

---

## Stage 4 — Triple retrieval node

[2026-07-24] | wrote graph/state.py | complete | PipelineState TypedDict schema for all LangGraph nodes
[2026-07-24] | wrote graph/nodes/triple_retrieval.py | complete | three parallel strategies via ThreadPoolExecutor, Option 3 pre-fetch architecture
[2026-07-24] | wrote eval/test_stage_4.py | complete | 10 tests
[2026-07-24] | fixed merge strategy to round-robin interleave | complete | concatenate-then-cap was exhausting cap before forced_disagreement contributed; ADR-13
[2026-07-24] | eval/test_stage_4.py passing | complete | 10/10 tests passed including forced_disagreement guaranteed representation

---

## Pre-Stage 5 changes

[2026-07-24] | switched pipeline model to gemini-3.1-flash-lite | complete | 500 RPD free tier vs 20 RPD; confirmed working; ADR-14

---

## Stage 5 — Transferability scoring node

[2026-07-27] | wrote graph/nodes/context_extraction.py | complete | extracts structured context from user message, sets clarification_needed if situation is vague
[2026-07-27] | wrote graph/nodes/transferability.py | complete | batched Gemini scoring, retry logic for missing tuple_ids, graceful degradation to defaults
[2026-07-27] | wrote graph/nodes/rerank_compress.py | complete | pure string construction, no LLM call, word-boundary truncation, low_confidence flag
[2026-07-27] | wrote eval/test_stage_5.py | complete | 14 tests
[2026-07-27] | fixed tuple_id matching — added retry for missing IDs | complete | ADR-15; retry calls Gemini only for missing candidates, not full rebatch
[2026-07-27] | eval/test_stage_5.py passing | complete | 14/14 tests passed

---

## Stage 6 — Perspective Engine + full pipeline assembly

[2026-07-28] | wrote graph/nodes/perspective_engine.py | complete | one batched Gemini call, retry on parse failure, logs to graph/logs/
[2026-07-28] | wrote graph/nodes/clarification.py | complete | graceful fallback question on any failure, always sets clarification_needed=True
[2026-07-28] | wrote graph/nodes/response_assembly.py | complete | pure assembly, no LLM call, attaches transferability objects by tuple_id
[2026-07-28] | wrote graph/pipeline.py | complete | full LangGraph graph assembled, conditional edge routes low_confidence to clarification branch
[2026-07-28] | wrote eval/test_stage_6.py | complete | 12 tests, full end-to-end pipeline
[2026-07-28] | eval/test_stage_6.py passing | complete | 12/12 tests passed, clarification branch verified, one transient 503 caught and handled gracefully by Stage 5 fallback

---

## Stage 7 — FastAPI backend

[2026-07-28] | wrote api/models.py | complete | Pydantic request and response models
[2026-07-28] | wrote api/main.py | complete | FastAPI app, /chat and /health endpoints, CORS configured
[2026-07-28] | wrote Procfile, railway.toml, render.yaml | complete | deployable to Railway or Render without code changes
[2026-07-28] | generated requirements.txt | complete | pinned deps for Render pip install
[2026-07-28] | verification passing | complete | imports clean, /health returns ok, /chat returns perspectives

---

## Stage 8 — React frontend

[2026-07-28] | integrated debate-dial UI into ui/ | complete | Lovable project stripped, TanStack Start preserved, all Lovable references removed
[2026-07-28] | advisor page rendering with mock data | complete | 4-column layout, knowledge graph, debate cards 2x2, conclusion panel, follow-up chat
[2026-07-28] | API wiring pending | noted | backend confirmed running on 8000, wiring to be completed next session
[2026-07-29] | wired AdvisorPage to real API | complete | perspectives mapping and error handling were already wired from prior session; added missing clarification state + amber banner UI for low_confidence responses
[2026-07-29] | wired FollowUpChat to real API | complete | replaced hardcoded canned reply with a real POST /chat call
[2026-07-29] | wired ChatPage to real API | complete | send handler already called /chat; reply text now names the responding founders and surfaces backend error field
[2026-07-29] | Stage 8 API wiring — build and endpoint verification | partial | `npm run build` passes clean; curl against live /chat confirms request/response contract matches api/models.py exactly; vite dev serves /advisor and /chat with no runtime errors
[2026-07-29] | manual browser click-through not performed | blocked | Neo4j (bolt://127.0.0.1:7687, http 7474) is not running locally — triple_retrieval returns zero candidates for every query, so low_confidence is always true and every query (including well-formed ones) routes to clarification. Perspective-card rendering path is wired and schema-correct but unverified against live data until Neo4j Desktop is started and reseeded.
[2026-07-29] | fixed clarification loop — word count gate | complete | ADR-17; 8+ words or any number forces extraction
[2026-07-29] | replaced hardcoded mock data with dynamic API data | complete | confidence, conclusion, transfers, knowledge graph highlighting
[2026-07-29] | fixed clarification UI state with session context | complete | enriched message sent on clarification follow-up
[2026-07-29] | created ui/vercel.json | complete | frontend deployment config
[2026-07-29] | refreshed requirements.txt | complete | pinned deps for Render
[2026-07-29] | verification note | open | eval/test_stage_6.py still 11/12 (perspectives empty) and live /chat still routes well-formed queries to clarification — root cause is unchanged from the 2026-07-29 blocker above (Neo4j unreachable, not the clarification gate). context_extraction's new gate confirmed working at its own layer via debug log inspection; rerank_compress.py independently forces low_confidence=True whenever scored_candidates is empty, which is what actually drives the clarification routing in pipeline.py while Neo4j is down.
[2026-07-29] | noted graph/edges.py is an empty file | open | CLAUDE.md's Stage 6 file list describes it as holding "confidence threshold logic for the conditional edge," but that logic is inlined directly in graph/pipeline.py (line ~36); graph/edges.py has no content. Pre-existing, not introduced this session — flagged for cleanup, not fixed here since out of scope.

---

## Stage 9 — Evaluation and faithfulness audit

---

## Stage 10 — Production deployment

---

## Architectural decisions log

All ADR entries live in CLAUDE.md. Copy the ADR line here when it is added so this log is also a quick reference.

ADR-1 | project start | Vertical slice development over layer-by-layer | Keeps each stage testable and demonstrable end-to-end | Layer-by-layer rejected because retrieval layer alone is not testable without generation
ADR-2 | project start | ChromaDB for vectors, Neo4j for graph, not one DB for both | Separation of concerns — each DB does what it is best at | Rejected: pgvector (no graph), Weaviate (paid at scale), single Neo4j (weaker vector search)
ADR-3 | project start | Decision tuples as atomic retrieval unit, not text chunks | Retrieves comparable decisions, not topically similar sentences | Rejected: naive chunking (loses decision structure), full document retrieval (too noisy)
ADR-4 | project start | Vercel for frontend locked, backend Railway vs Render deferred | Vercel is best React host; backend decision requires cost/config comparison at deploy time | Rejected: single host for both (complicates Python runtime on Vercel)
ADR-5 | project start | No fine-tuning or RL in v1 | Token budget, time, and overfitting risk on small corpus | Revisit if corpus expands beyond 500 tuples
ADR-6 | 2026-07-24 | Replaced decision_type with decision_category + decision_context | decision_type enum was founder-specific and would not generalize to other domains; universal archetypes (resource/people/strategy/execution/exit) apply across all domains while decision_context carries domain-specific detail | Rejected: keeping decision_type and adding domain-specific enums per domain (would require schema branching and incompatible tuple formats)
ADR-7 | 2026-07-24 | Added Domain node to Neo4j graph | Without domain scoping, beliefs and experiences from multiple domains contaminate retrieval; Domain node enables multi-domain queries without separate databases | Rejected: separate Neo4j database per domain (operationally expensive, no cross-domain querying possible)
ADR-8 | 2026-07-24 | Renamed Decision node to Experience, MADE to HAD, LED_TO to RESULTED_IN, SIMILAR_TO to RESEMBLES | Experience is domain-neutral and represents the full situation→choice→outcome arc; Decision implies only the moment of choice | Rejected: keeping Decision (locks terminology to choice-moment framing, misleading for domains where the interesting part is the outcome)
ADR-9 | 2026-07-24 | Added four universal transferability dimensions: time_pressure, information_quality, reversibility, authority_level | These dimensions apply across all domains and significantly affect whether a retrieved experience transfers to the user's situation | Will be implemented in Stage 5; not extracted from corpus, scored by the transferability node at query time
ADR-10 | 2026-07-24 | Extraction performed natively by Claude Code rather than via LLM API calls | Claude-class extraction quality significantly higher than Gemini Flash for nuanced reasoning and hindsight fields; extraction is one-time offline cost; scripts retained for documentation and future re-extraction if corpus expands | Rejected: Gemini Flash API extraction (lower quality on subtle fields), manual extraction (not scalable)
ADR-11 | 2026-07-24 | Capped contradiction-generation belief pairs to MAX_PAIRS_PER_PERSON_PAIR=3 per person-pair, selecting each of person1's beliefs against person2's longest matching belief, instead of comparing all cross-person pairs | Full O(n^2) pairwise comparison across the 8 profiles produced 1792 cross-person pairs (~30 min runtime at 1 Gemini call/sec, free-tier rate-limit risk); a per-person-pair cap guarantees every one of the 28 person-pairs is still evaluated, keeping runtime under 2 minutes | Rejected: flat global cap of 50 pairs (risked randomly dropping required pairs like Graham-vs-Levels on VC funding), no cap (correct but too slow and rate-limit risky)
ADR-12 | 2026-07-24 | Switched contradiction generation from Gemini to Groq | Gemini 2.5 Flash free tier is 20 calls/day, exhausted after 22 calls — cannot run 84 pairs; Groq free tier has no comparable daily ceiling; llama-3.1-8b-instant quality is sufficient for the simple binary contradiction prompt | Gemini remains primary for all runtime generation in Stages 5-6; Groq handles only this one-time offline step | Rejected: reducing pairs further (weakens graph), waiting for quota reset (same wall next run)
ADR-13 | 2026-07-24 | Round-robin interleave merge for triple retrieval results | Concatenate-then-cap merge allowed situation_similarity + belief_similarity to exhaust the 30-candidate cap before forced_disagreement contributed any results, defeating the guaranteed-disagreement guarantee; round-robin interleave ensures all three strategies contribute as long as each returns at least 1 result | Rejected: fixed slot allocation per strategy (brittle — wastes slots if a strategy returns fewer than its reserved share), concatenate-then-cap (proven to fail Test 8 in practice)
ADR-16 | 2026-07-28 | CORS allows wildcard vercel.app subdomains plus configurable ALLOWED_ORIGINS env var | Vercel generates unique preview URLs per deployment making static origin whitelisting fragile; wildcard covers all preview and production Vercel URLs while ALLOWED_ORIGINS handles custom domains | Rejected: static origin list (breaks on every new Vercel preview deployment)

---

## Blockers and open questions

[11 July 2025] | example: is Neo4j Desktop required for local dev, or can we use a Docker container instead? | open | —
[11 July 2026] | CLAUDE.md specifies gemini-1.5-flash but Google has fully retired that model (404 Not Found). Need an ADR entry updating the model choice before Stage 2+ extraction code is written against it. | open | Currently using gemini-2.5-flash as a stand-in in hello_gemini.py and eval/test_stage_0.py only
