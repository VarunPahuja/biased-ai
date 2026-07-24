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
Update LOG.md under Stage 1 with these entries dated today (2026-07-24):

[2026-07-24] | fetched 15/19 corpus files via fetch_corpus.py | complete | 4 blocked by 403 (Zavadskiy x2, Fishkin x2) — fetched manually
[2026-07-24] | manually fetched 4 blocked URLs | complete | Zavadskiy and Fishkin pieces copy-pasted from browser
[2026-07-24] | replaced Levels bootstrapped post (270 words) with Lex Fridman transcript | complete | full transcript saved as levels_lex_fridman_transcript.txt
[2026-07-24] | replaced fabricated Hashmi CSCult text with real post | complete | verified against source — contains Ritik, CodeChef chapter, shutdown announcement
[2026-07-24] | created 18 .meta.json files | complete | one per corpus file, word counts filled from actual text
[2026-07-24] | hashmi accepted as single-source | complete | no second post with decision-narrative density on his Medium; test_stage_1.py updated to require min 1 file for hashmi
[2026-07-24] | eval/test_stage_1.py passing | complete | 0 required failures, 1 warn (HTML characters in hashmi file — angle brackets in text, not actual tags)

Do not modify anything else.

## Stage 2 — Extraction pipeline

[2026-07-24] | performed extraction natively via Claude Code | complete | 86 tuples across 8 people, all passing schema and verbatim checks
[2026-07-24] | tuple counts: graham 5, levels 21, lu 10, gascoigne 18, hashmi 5, zavadskiy 10, fishkin 9, kahl 8 | complete | graham and hashmi below DoD minimum — source material limit not conservatism
[2026-07-24] | 8 personality profiles extracted | complete | all passing field validation, beliefs are specific and person-distinct
[2026-07-24] | verbatim source_excerpt check passed | complete | 3 punctuation mismatches caught and fixed, zero fabricated excerpts
[2026-07-24] | wrote extraction/validate.py | complete | 86/86 tuples valid, 8/8 profiles valid
[2026-07-24] | 86 tuples below CLAUDE.md 120-tuple minimum | noted | driven by thin source material for graham/hashmi/kahl — decision to accept rather than force low-quality tuples

---

## Stage 3 — Data layer (ChromaDB + Neo4j)

---

## Stage 4 — Triple retrieval node

---

## Stage 5 — Transferability scoring node

---

## Stage 6 — Perspective Engine + full pipeline assembly

---

## Stage 7 — FastAPI backend

---

## Stage 8 — React frontend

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

---

## Blockers and open questions

[11 July 2025] | example: is Neo4j Desktop required for local dev, or can we use a Docker container instead? | open | —
[11 July 2026] | CLAUDE.md specifies gemini-1.5-flash but Google has fully retired that model (404 Not Found). Need an ADR entry updating the model choice before Stage 2+ extraction code is written against it. | open | Currently using gemini-2.5-flash as a stand-in in hello_gemini.py and eval/test_stage_0.py only
