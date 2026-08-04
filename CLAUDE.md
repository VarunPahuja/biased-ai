# CLAUDE.md — Biased AI
> Single source of truth. Architecture, process, toolchain, and rules all live here.
> Anyone joining this project reads only this document.

---

## What this project is

An AI advisor that refuses to play it safe. Instead of averaging advice into safe consensus answers, it retrieves real decisions made by real people, scores how well those decisions transfer to the user's situation, and responds as multiple named, opinionated, grounded perspectives — not one blended answer.

The bias is the point. The system is honest about whose bias you are getting and why it may or may not apply to you.

**V1 domain:** Founder and cofounder decisions.
**Corpus:** Paul Graham, Pieter Levels, Yiren Lu, Joel Gascoigne, Saud Hashmi, Maxim Zavadskiy, Rand Fishkin, Arvid Kahl.

---

## Core concepts (read before touching any code)

**Decision tuple**
The atomic unit of the system. Not a text chunk — a structured bundle extracted from real source material representing one real decision a person made.

```json
{
  "tuple_id": "uuid",
  "person_id": "paul_graham",
  "domain": "founders",
  "decision_category": "resource | people | strategy | execution | exit",
  "decision_context": "string — short domain-specific description (e.g. \"decided to raise VC funding\", \"decided to go solo\")",
  "situation": "string",
  "options_considered": ["string"],
  "decision_made": "string",
  "reasoning": "string",
  "outcome": "string",
  "hindsight": "string",
  "confidence_in_hindsight": "high | medium | low",
  "stage": "idea | pre-revenue | early | growth",
  "stakes": "low | medium | high | existential",
  "geography": "string",
  "source_url": "string",
  "source_excerpt": "string"
}
```

**Personality profile**
Per-person belief system extracted from their writing. Gives the system its opinionated voice when generating responses.

```json
{
  "person_id": "pieter_levels",
  "name": "Pieter Levels",
  "core_beliefs": ["string"],
  "risk_tolerance": "low | medium | high",
  "known_biases": ["string"],
  "anti_beliefs": ["string"],
  "stage_context": "string",
  "funding_stance": "bootstrap | vc | neutral",
  "writing_voice": "string",
  "source_urls": ["string"]
}
```

**Graph schema**
The Neo4j belief and experience graph, scoped so multiple domains can share one database without one domain's beliefs or experiences contaminating another's retrieval.

Nodes:
```
Domain     — a retrieval domain (e.g. "founder decisions")
Person     — a real person in the corpus
Experience — one situation → choice → outcome → hindsight arc (extracted from a Decision tuple)
Outcome    — the result of an experience
Belief     — a person's documented belief
```

Edges:
```
(Domain)-[:CONTAINS]->(Experience)
(Domain)-[:FEATURES]->(Person)
(Person)-[:HAD]->(Experience)
(Experience)-[:RESULTED_IN]->(Outcome)
(Person)-[:HOLDS]->(Belief)
(Belief)-[:CONTRADICTS {weight: float, domain: string}]->(Belief)
(Experience)-[:RESEMBLES]->(Experience)
```

`CONTRADICTS` carries two properties: `weight` (float, 0.0–1.0, strength of the contradiction) and `domain` (string, which domain the contradiction belongs to). This keeps forced-disagreement retrieval domain-scoped once a second domain is added.

**Triple retrieval**
Three retrieval strategies run in parallel on every query:
1. Situation similarity — vector search on tuples for similar situations
2. Belief similarity — metadata filter on person profiles for relevant worldviews
3. Forced disagreement — diversity-forced rerank to deliberately surface conflicting stances

**Transferability score**
Per retrieved tuple: how well does this case actually map to the user's situation? Outputs a similarity percentage plus named differences (stage, stakes, geography, risk profile). This is the differentiator — the system does not pretend every retrieved case applies equally.

In addition to stage, stakes, and geography, four universal dimensions are scored by the transferability node in Stage 5 (not extracted from the corpus): `time_pressure`, `information_quality`, `reversibility`, `authority_level`. See Stage 5 for full definitions and enum values.

**Perspective Engine**
Final generation layer. Produces N named, distinct, opinionated responses — each grounded in a real person and real tuple, each with a transferability caveat. Never produces one blended answer.

---

## Tech stack

| Layer | Tool | Notes |
|---|---|---|
| Orchestration | LangGraph | Nodes, conditional edges, branching |
| LLM primary | Gemini 1.5 Flash | Extraction, generation, scoring |
| LLM fallback | Groq llama-3.1-8b-instant | Free, fast fallback |
| Embeddings | Gemini text-embedding-004 | Same API key as Flash |
| Vector DB | ChromaDB | Local dev, persistent volume on deploy |
| Graph DB | Neo4j Desktop (dev) / AuraDB free tier (prod) | CONTRADICTS edges |
| Backend | FastAPI + Python 3.11+ | Thin API layer |
| Frontend | React + Vite + Tailwind | No component library |
| Data format | JSON | Flat files during extraction |
| Env management | python-dotenv | .env for all keys |
| Package manager | uv | Faster than pip |
| Frontend deploy | Vercel | Locked |
| Backend deploy | Railway or Render (TBD) | Must work with both |

---

## Project structure

```
biased-ai/
├── CLAUDE.md
├── .env
├── .env.example
├── pyproject.toml
├── .gitignore
│
├── corpus/                        raw source material (.txt files per person)
│   ├── graham/
│   ├── levels/
│   ├── lu/
│   ├── gascoigne/
│   ├── hashmi/
│   ├── zavadskiy/
│   ├── fishkin/
│   └── kahl/
│
├── extraction/                    one-time offline pipeline
│   ├── extract_tuples.py
│   ├── extract_profiles.py
│   ├── prompts/
│   │   ├── tuple_extraction.txt
│   │   └── profile_extraction.txt
│   └── extracted/
│       ├── tuples.json            ~150 decision tuples, spot checked
│       └── profiles.json          8 personality profiles, spot checked
│
├── db/
│   ├── chroma_store.py
│   ├── neo4j_store.py
│   └── seed.py
│
├── graph/
│   ├── state.py
│   ├── nodes/
│   │   ├── context_extraction.py
│   │   ├── triple_retrieval.py
│   │   ├── transferability.py
│   │   ├── rerank_compress.py
│   │   ├── perspective_engine.py
│   │   ├── clarification.py
│   │   └── response_assembly.py
│   ├── edges.py
│   └── pipeline.py
│
├── api/
│   └── main.py
│
├── ui/
│   ├── src/
│   │   ├── components/
│   │   │   ├── ChatInput.jsx
│   │   │   ├── PerspectiveCard.jsx
│   │   │   └── TransferabilityBadge.jsx
│   │   └── App.jsx
│   └── index.html
│
└── eval/
    ├── test_questions.json
    └── run_eval.py
```

---

## Pipeline flow

```
User input
    ↓
context_extraction       — extract situation, decision_category, stage, stakes, constraints
    ↓
triple_retrieval         — parallel: situation similarity + belief similarity + forced disagreement
    ↓
transferability_scoring  — score each retrieved tuple, name the differences
    ↓
rerank_compress          — top 5-6 tuples, compress each to ~100 tokens
    ↓
[conditional edge]
    ├── low confidence   → clarification node → re-retrieve
    └── strong retrieval → perspective_engine
    ↓
perspective_engine       — N named, grounded, opinionated perspectives
    ↓
response_assembly        — final output: perspectives + bias disclosure + transferability scores
    ↓
UI
```

---

## What makes this different from a standard RAG app

Standard RAG retrieves topically similar text chunks and sends them to an LLM.

This system:
1. Retrieves structured decisions (not text chunks) — situation, reasoning, outcome, hindsight
2. Runs three retrieval strategies in parallel, one of which deliberately forces disagreement
3. Scores transferability per retrieved case — not all retrieved cases are treated as equally applicable
4. Generates multiple named, opinionated perspectives grounded in specific real people — not one synthesised answer
5. Exposes bias explicitly — whose opinion it is, what they are biased toward, and where it may not apply

The conditional edge (low confidence → clarification) is specifically why LangGraph is used over plain LangChain chains. Linear chains cannot branch or loop back.

---

## Corpus sources (verified)

| Person | Source type | Stance |
|---|---|---|
| Paul Graham | Essays — paulgraham.com | Pro-VC, pro-ambition, move fast |
| Pieter Levels | Blog — levels.io | Anti-VC, bootstrap, solo founder |
| Yiren Lu | Essay — yirenlu.com | Cofounder breakup, vision misalignment |
| Joel Gascoigne | Fast Company interview + blog | Burnout, cofounder departure, layoffs |
| Saud Hashmi | Blog post | College startup failure, non-US perspective |
| Maxim Zavadskiy | Blog post | Pivot paralysis, indie founder |
| Rand Fishkin | Blog — sparktoro.com | VC regret, strategy flip consequences |
| Arvid Kahl | Blog + book — thebootstrappedfounder.com | Bootstrap exit, nuts-and-bolts founder |

---

## Evaluation criteria

Since there is no ground truth for novel situations the corpus never addressed, eval is about:

1. Faithfulness — does the output accurately reflect what the source person actually said and believed, or did it drift toward generic AI consensus?
2. Transferability honesty — does the system correctly flag when a retrieved case does not map well to the user's situation?
3. Disagreement quality — are the named perspectives genuinely distinct, or are they subtle variations of the same answer?
4. No hallucinated experience — every claim in a perspective must be traceable to a real tuple in the corpus

---

## Environment variables

```
GOOGLE_API_KEY=          # Gemini Flash + text-embedding-004
GROQ_API_KEY=            # Groq llama-3.1-8b-instant fallback
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=
NEO4J_AURA_URI=          # prod only — AuraDB free tier
```

---

## What to say in interviews

Do not say: "I built a RAG app."

Say: "Standard RAG retrieves topically similar text. I retrieve comparable decisions — structured as situation, reasoning, outcome, hindsight tuples — and explicitly score how well each retrieved case transfers to the user's actual context. The system deliberately surfaces disagreement rather than consensus, because the bias is the point. The LangGraph architecture handles low-confidence retrieval by branching to ask a clarifying question and re-retrieving rather than hallucinating a confident answer."

---

---

# DEVELOPMENT PROCESS

---

## Development philosophy

- Vertical slices only. Every stage delivers one complete, testable capability end-to-end. Never build a layer in isolation that nothing else can yet use.
- Each stage has exactly one goal. If you find yourself doing two unrelated things, stop. One of them is a separate stage.
- Quality over speed within a stage. Once a stage is done it is done. No returning to fix sloppy work from three stages ago — that is technical debt, and it compounds.
- AI writes, you verify. Claude Code proposes structure and waits for approval on architecture decisions. It fills in implementation after approval. You run the test script. You read the output. You decide if it passes.
- Every architectural decision gets one line in the ADR log at the bottom of this file. No exceptions.
- Schema changes require explicit approval before any code that depends on that schema is written.

---

## Tool responsibilities

### Claude.ai (this chat)
- Architecture decisions and tradeoffs
- Generating Claude Code prompts calibrated to the current stage
- Reviewing stage output and deciding if it passes Definition of Done
- Writing and updating CLAUDE.md
- Answering "why" questions

**Never:** write implementation code directly here, make decisions about file structure without logging them, move to the next stage without DoD sign-off

### Claude Code
- Writing full files once structure is approved
- Following the current stage scope exactly — nothing outside it
- Adding inline comments only on non-obvious logic
- Running test scripts and reporting output
- Never refactoring outside the current stage scope without asking

**Never:** make architectural decisions autonomously, change the schema without being told to, work outside the current stage's file list, combine two stages into one session

### Gemini API
- LLM calls for extraction, generation, scoring, and embeddings
- Primary for all inference

**Never:** used for architecture or planning

### Groq API
- Fallback only — invoked when Gemini rate limits or fails
- Same prompt format as Gemini calls, just a different client

### ChromaDB
- Vector storage and similarity search for decision tuples
- Local in development, persistent volume in production

**Never:** used for graph relationships or belief contradictions — that is Neo4j's job

### Neo4j Desktop / AuraDB
- Graph layer only: Domain → Person → Experience → Outcome → Belief nodes
- CONTRADICTS edges between conflicting beliefs power forced disagreement retrieval
- AuraDB free tier for production (no credit card required)

**Never:** used for vector similarity — that is ChromaDB's job

### Vercel
- Frontend deployment only
- Connects to backend via environment variable VITE_API_URL

**Never:** used to host the backend

### Railway / Render
- Backend deployment (FastAPI)
- Decision between Railway and Render is deferred — code must work with both
- Backend must read all config from environment variables, no hardcoded URLs

### GitHub
- Commit at the end of every stage, not mid-stage
- One commit per stage with message format: `[STAGE-N] description`
- Never commit .env, extracted JSON larger than 1MB, or ChromaDB local files

---

## Engineering rules

1. No hardcoded strings. Every model name, threshold value, DB URI, and API key lives in .env or a constants file.
2. No mixed responsibilities. Each file does one thing. chroma_store.py does not call the LLM. perspective_engine.py does not touch the DB.
3. Schema is locked per stage. Once a stage using a schema is complete, the schema does not change without a new stage and ADR entry.
4. Every external call (Gemini, Groq, Neo4j, ChromaDB) has a try/except with a meaningful error message. Silent failures are not allowed.
5. Backend must be stateless. No in-memory session state. All state lives in the DB or is passed explicitly.
6. Frontend never calls Neo4j or ChromaDB directly. All data goes through the FastAPI backend.
7. No placeholder comments like "# TODO: implement this". Either implement it or do not write the function.
8. Every function that calls an LLM must log the prompt and response to a local debug log during development. This makes faithfulness checking possible.

---

## Coding standards

- Python: snake_case, type hints on all function signatures, docstring on every non-trivial function
- React: functional components only, props typed with PropTypes or JSDoc, one component per file
- File naming: snake_case for Python, PascalCase for React components
- No unused imports
- No commented-out code in committed files
- Constants in ALL_CAPS in a dedicated constants.py or constants.js

---

## Git workflow

```
main          — always deployable, never commit broken code here
dev           — active development branch
stage/N-name  — one branch per stage, merged into dev on DoD, dev merged into main on milestone
```

Commit message format:
```
[STAGE-N] short description
- what was added
- what was verified
- what was explicitly left out of scope
```

---

## Testing philosophy

- Every stage gets one automated test script that you run yourself
- Test scripts live in eval/ and are named test_stage_N.py
- Tests cover: happy path, empty input, missing data, wrong type, API failure simulation
- Manual verification checklist runs after the automated script passes
- A stage does not pass DoD until both automated and manual checks pass
- Test scripts are written by Claude Code as part of the stage, not as an afterthought

---

## AI collaboration rules

### Claude Code must stop and ask before:
- Changing any schema field name or type
- Adding a new dependency not already in pyproject.toml
- Creating a file not listed in the current stage's file list
- Making an architectural decision (e.g. how two nodes communicate, what the confidence threshold is)
- Refactoring code from a previous stage
- Writing a function that crosses a responsibility boundary (e.g. a retrieval function that also generates)

### Claude Code may proceed without asking:
- Filling in implementation of an approved structure
- Adding error handling and logging
- Writing docstrings and inline comments
- Running the test script and reporting results
- Fixing a bug that is clearly within the current stage's scope

### Claude.ai (this chat) must be consulted before:
- Moving to the next stage
- Any decision that would require changing this document
- Any decision that affects more than one stage
- Choosing between two valid technical approaches

---

## ADR log (Architectural Decision Record)

Every architectural decision gets one entry here. Format:

```
ADR-N | date | decision | reason | alternatives rejected
```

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
ADR-14 | 2026-07-24 | Switched pipeline runtime model from gemini-2.5-flash to gemini-3.1-flash-lite | gemini-2.5-flash free tier is 20 RPD — at 7-8 calls per query that allows only 2-3 queries per day before quota exhaustion; gemini-3.1-flash-lite free tier is 500 RPD, confirmed working with same API key; at 3 calls per query (batched transferability) gives 166 query cycles per day | Rejected: paying for API access (unnecessary for portfolio/demo), keeping gemini-2.5-flash (20 RPD too low for development)
ADR-15 | 2026-07-27 | Added retry logic for missing tuple_ids in batched transferability scoring response | gemini-3.1-flash-lite sometimes duplicates or drops tuple_ids in 30-item batched JSON responses; dict-based matching silently overwrote duplicates and missing candidates fell through to default scores; added post-parse validation that detects missing IDs and retries with a smaller batch containing only the missing candidates | Rejected: positional matching (fragile if Gemini returns fewer items than sent — silently misattributes every subsequent item), shrinking batch to 15 (reduces but does not eliminate the problem)
ADR-17 | 2026-07-29 | Word-count + number gate on clarification to prevent stateless loop | each API call is stateless so clarification context is lost between turns; gate forces extraction on any message with 8+ words or numbers, preventing infinite clarification loop | Rejected: session_id stateful approach (over-engineered for v1)

---

---

# DEVELOPMENT STAGES

---

## Stage 0 — Project foundation

**Goal:** Repo exists, tools are installed, keys work, you can run a Python file that calls Gemini and gets a response.

**Why this stage exists:** Every stage after this assumes the environment works. If you skip this and hit a toolchain bug in Stage 2, you will not know if the bug is your code or your setup.

**Deliverables:**
- Initialised git repo with dev and main branches
- uv environment with core dependencies installed
- .env with working Gemini and Groq keys
- .env.example with placeholders (committed to git)
- .gitignore covering .env, __pycache__, chroma_store/, *.json in extracted/
- hello_gemini.py — calls Gemini Flash, prints response, confirms key works
- hello_groq.py — calls Groq, prints response, confirms fallback works
- pyproject.toml with all dependencies declared

**Files expected:**
```
.env
.env.example
.gitignore
pyproject.toml
CLAUDE.md
hello_gemini.py
hello_groq.py
```

**Dependencies:** None. This is the root.

**Manual verification checklist:**
- [ ] `uv run hello_gemini.py` prints a real Gemini response
- [ ] `uv run hello_groq.py` prints a real Groq response
- [ ] `git status` shows .env is not tracked
- [ ] pyproject.toml lists every dependency used

**Automated test:** eval/test_stage_0.py — verifies both API keys return non-empty responses with correct status codes, and that .env is not in git history

**Definition of Done:** Both API calls work. Repo is clean. .env is not committed.

**Common mistakes:**
- Committing .env before adding it to .gitignore
- Using pip instead of uv and then mixing environments mid-project
- Skipping hello_groq.py because "we'll add it later" — add it now while you are thinking about it

**Never during this stage:**
- Write any extraction, pipeline, or UI code
- Install dependencies without adding them to pyproject.toml

---

## Stage 1 — Corpus collection

**Goal:** Raw source material for all 8 people exists as clean .txt files in /corpus. No extraction yet — just the raw text.

**Why this stage exists:** Extraction quality depends entirely on input quality. If the raw text is malformed, truncated, or mixed with unrelated content, every tuple downstream is compromised. This stage is about getting clean inputs before running anything automated.

**Deliverables:**
- At least 2 .txt files per person in their corpus subfolder
- Each file is a single coherent piece — one essay, one post, one interview transcript
- Each file has a companion .meta.json with: source_url, person_id, date_published, content_type
- corpus/README.md listing every file, its source, and why it was chosen

**Files expected:**
```
corpus/graham/*.txt + *.meta.json
corpus/levels/*.txt + *.meta.json
corpus/lu/*.txt + *.meta.json
corpus/gascoigne/*.txt + *.meta.json
corpus/hashmi/*.txt + *.meta.json
corpus/zavadskiy/*.txt + *.meta.json
corpus/fishkin/*.txt + *.meta.json
corpus/kahl/*.txt + *.meta.json
corpus/README.md
```

**Dependencies:** Stage 0 complete.

**Manual verification checklist:**
- [ ] Every .txt file is readable and contains actual essay/post content, not HTML tags or boilerplate
- [ ] Every .txt has a matching .meta.json
- [ ] At least one file per person contains a clear decision narrative (situation → choice → outcome)
- [ ] No file contains content from more than one person
- [ ] corpus/README.md is complete

**Automated test:** eval/test_stage_1.py — checks every person has at least 2 .txt files, every .txt has a .meta.json, every .meta.json has required fields, no .txt is under 500 words (too short to extract from)

**Definition of Done:** 16+ .txt files across 8 people, all with meta, all passing automated checks, README complete.

**Common mistakes:**
- Pasting HTML instead of plain text — strip all tags before saving
- Saving one giant file per person that mixes multiple essays — keep them separate, one piece per file
- Skipping the .meta.json and "remembering" the source URL — you will not remember it

**Never during this stage:**
- Run any extraction
- Write any Python beyond the test script
- Start Stage 2 until README is complete and test passes

---

## Stage 2 — Extraction pipeline

**Goal:** Two scripts (extract_tuples.py and extract_profiles.py) read the corpus, call Gemini, and produce clean JSON. You have ~150 verified decision tuples and 8 verified personality profiles.

**Why this stage exists:** This is the hardest data quality gate in the entire project. Everything the pipeline retrieves, scores, and generates is derived from these tuples. Garbage in, garbage out — permanently.

**Deliverables:**
- extraction/prompts/tuple_extraction.txt — the prompt template (domain-agnostic, person and text injected at runtime)
- extraction/prompts/profile_extraction.txt — the prompt template for profiles
- extraction/extract_tuples.py — reads corpus, calls Gemini per file, validates output schema, writes tuples.json
- extraction/extract_profiles.py — reads corpus per person, calls Gemini, validates output schema, writes profiles.json
- extraction/extracted/tuples.json — all tuples, schema-valid
- extraction/extracted/profiles.json — all profiles, schema-valid
- extraction/validate.py — schema validator you can run at any time

**Files expected:**
```
extraction/prompts/tuple_extraction.txt
extraction/prompts/profile_extraction.txt
extraction/extract_tuples.py
extraction/extract_profiles.py
extraction/validate.py
extraction/extracted/tuples.json
extraction/extracted/profiles.json
```

**Dependencies:** Stage 1 complete and verified.

**Manual verification checklist (this one is thorough — do not skip items):**
- [ ] Run validate.py — zero schema errors
- [ ] Pick 5 tuples from graham/ — open the source .txt — confirm the tuple's situation, reasoning, and hindsight actually appear in the source text and are not paraphrased into generic advice
- [ ] Pick 5 tuples from levels/ — same check
- [ ] Pick 3 tuples each from the remaining 6 people — same check
- [ ] Check 3 profiles — confirm core_beliefs and known_biases are specific and opinionated, not generic ("believes in hard work" is a failure, "believes VC funding corrupts product decisions" is a pass)
- [ ] Confirm no two people share identical belief entries
- [ ] Confirm every tuple has a non-empty source_excerpt that quotes the original text

**Automated test:** eval/test_stage_2.py — validates JSON schema for all tuples and profiles, checks no required field is null, checks source_excerpt is non-empty, checks minimum tuple count per person (10+), checks belief entries are not duplicate across profiles

**Definition of Done:** validate.py passes, automated test passes, manual spot-check passes for all 8 people. Minimum 120 tuples total (target 150).

**Common mistakes:**
- Trusting Gemini output without checking — it will flatten opinions into safe summaries if the prompt is not sharp enough
- Letting tuples through where reasoning is "it seemed like the right choice" — that is not reasoning, re-extract
- Not checking that source_excerpt actually exists in the source file — hallucinated excerpts invalidate the whole faithfulness claim

**Never during this stage:**
- Touch ChromaDB, Neo4j, or any pipeline code
- Move on if any person has fewer than 10 tuples
- Accept a profile where known_biases is an empty array

---

## Stage 3 — Data layer (ChromaDB + Neo4j)

**Goal:** Tuples are embedded and stored in ChromaDB. Belief graph is built in Neo4j with CONTRADICTS edges. Both databases are queryable with a test script.

**Why this stage exists:** The retrieval layer (Stage 4) depends entirely on these stores existing and being queryable. This stage is purely infrastructure — no LLM generation happens here.

**Deliverables:**
- db/chroma_store.py — embed tuples using Gemini text-embedding-004, store with metadata, expose similarity_search(query, n, filters) function
- db/neo4j_store.py — build Domain, Person, Experience, Belief nodes; build CONTRADICTS edges between opposing beliefs (scoped per domain); expose belief_search(person_id) and contradiction_search(belief) functions
- db/seed.py — orchestrates both: reads extracted JSON, calls both stores, reports counts
- db/constants.py — collection names, node labels, relationship types

**Files expected:**
```
db/chroma_store.py
db/neo4j_store.py
db/seed.py
db/constants.py
```

**Dependencies:** Stage 2 complete. Neo4j Desktop running locally. ChromaDB installed.

**Manual verification checklist:**
- [ ] Run seed.py — confirms N tuples inserted into ChromaDB, N nodes and M edges created in Neo4j
- [ ] Open Neo4j Browser — visually confirm Domain → Person → HAD → Experience → RESULTED_IN → Outcome graph exists
- [ ] Open Neo4j Browser — visually confirm at least 3 CONTRADICTS edges between beliefs (e.g. Graham's "raise VC" contradicts Levels' "never raise VC")
- [ ] Run a manual ChromaDB query for "should I raise funding" — confirm it returns tuples from multiple people, not all from one person
- [ ] Confirm metadata filters work — query ChromaDB filtered to person_id="paul_graham" returns only Graham tuples

**Automated test:** eval/test_stage_3.py — seeds a test collection with 5 known tuples, queries for a known situation, asserts the correct tuple is in top 3 results, queries Neo4j for a known CONTRADICTS edge, asserts it exists, tears down test data after

**Definition of Done:** seed.py runs without errors, automated test passes, CONTRADICTS edges visible in Neo4j Browser, ChromaDB returns sensible results for 3 manual queries.

**Common mistakes:**
- Building CONTRADICTS edges based on topic alone ("both mention funding") instead of actual opposing stances ("one says raise, one says never raise")
- Embedding the raw tuple JSON string instead of a human-readable sentence constructed from the tuple fields — the embedding must represent meaning, not JSON syntax
- Forgetting to store person_id, stage, stakes, and decision_category as ChromaDB metadata — these are required for filtered retrieval in Stage 4

**Never during this stage:**
- Write any LangGraph node code
- Write any API or UI code
- Run seed.py on production DB before local is verified

---

## Stage 4 — Triple retrieval node

**Goal:** A single LangGraph node (triple_retrieval.py) runs all three retrieval strategies in parallel and returns a combined, deduplicated list of candidate tuples. Testable in isolation.

**Why this stage exists:** Retrieval is the core differentiator of this system. It must be verified independently before being composed into the full pipeline — if retrieval is wrong, everything downstream is wrong and you will not know where the fault is.

**Deliverables:**
- graph/state.py — defines the TypedDict shared state object passed between all nodes
- graph/nodes/triple_retrieval.py — implements all three strategies, deduplicates, returns candidates
- Retrieval strategy 1: ChromaDB similarity search on user situation
- Retrieval strategy 2: Neo4j belief metadata filter to find people whose profiles match the query context
- Retrieval strategy 3: Force diversity by including tuples from people whose beliefs CONTRADICT the top similarity results

**Files expected:**
```
graph/state.py
graph/nodes/triple_retrieval.py
```

**Dependencies:** Stage 3 complete and seeded.

**Manual verification checklist:**
- [ ] Query "should I raise VC or bootstrap" — confirm results include at least one pro-VC tuple AND one anti-VC tuple (forced disagreement working)
- [ ] Query "my cofounder and I are not aligned" — confirm Yiren Lu tuples appear in results
- [ ] Query a very specific niche situation — confirm results include a transferability warning candidate (situation that partially matches but has notable differences)
- [ ] Confirm no duplicate tuple_ids in the returned list
- [ ] Confirm results include tuples from at least 3 different people for a broad query

**Automated test:** eval/test_stage_4.py — 5 known queries, asserts minimum result count, asserts disagreement exists (at least 2 opposing decision_made values in results), asserts no duplicate tuple_ids, asserts all returned tuples have required fields

**Definition of Done:** Automated test passes, manual checklist passes for all 3 queries.

**Common mistakes:**
- Implementing similarity search only and calling it "triple retrieval" — all three strategies must run
- Deduplication by index position instead of tuple_id — use the ID
- Not using LangGraph parallel execution for the three strategies — they should run concurrently, not sequentially

**Never during this stage:**
- Implement transferability scoring — that is Stage 5
- Implement any generation — that is Stage 6
- Change the state.py schema without updating this document and creating an ADR entry

---

## Stage 5 — Transferability scoring node

**Goal:** A LangGraph node scores each retrieved tuple against the user's context and returns a structured transferability object per tuple. The score is not a number alone — it includes named differences.

**Why this stage exists:** This is the primary differentiator from standard RAG. It must be built and verified before generation so that the Perspective Engine receives pre-scored candidates, not raw tuples.

**Deliverables:**
- graph/nodes/context_extraction.py — extracts structured context (situation, decision_category, stage, stakes, geography, constraints) from user input using Gemini
- graph/nodes/transferability.py — scores each candidate tuple against extracted context, outputs transferability object per tuple
- graph/nodes/rerank_compress.py — sorts by transferability score, takes top 5-6, compresses each to ~100 token summary

Transferability object schema:
```json
{
  "tuple_id": "string",
  "similarity_score": 0.82,
  "differences": [
    "User has family obligations, source person did not",
    "Different funding environment (India vs US)"
  ],
  "time_pressure": "immediate | days | weeks | open-ended",
  "information_quality": "data-driven | mixed | gut-feeling",
  "reversibility": "reversible | costly-to-reverse | irreversible",
  "authority_level": "sole | consensus | approval-required",
  "recommendation": "apply_with_caution | apply_directly | low_relevance",
  "compressed_summary": "string ~100 tokens"
}
```

Universal transferability dimensions (scored by the transferability node at query time, based on the `situation` and `reasoning` fields of each retrieved tuple — not extracted from the corpus during Stage 2):
- `time_pressure`: `immediate | days | weeks | open-ended` — was this decision made under urgency or with time to deliberate?
- `information_quality`: `data-driven | mixed | gut-feeling` — did they have good data or were they deciding under genuine uncertainty?
- `reversibility`: `reversible | costly-to-reverse | irreversible` — how hard was it to undo this decision after making it?
- `authority_level`: `sole | consensus | approval-required` — were they the sole decision maker or did they need consensus or approval from others?

**Files expected:**
```
graph/nodes/context_extraction.py
graph/nodes/transferability.py
graph/nodes/rerank_compress.py
```

**Dependencies:** Stage 4 complete.

**Manual verification checklist:**
- [ ] Give a query from an Indian early-stage founder — confirm "geography" and "funding environment" appear in differences for US-based tuples
- [ ] Give a query from someone with a cofounder — confirm solo-founder tuples are flagged with a differences entry
- [ ] Confirm top 5 selected tuples include at least one "apply_with_caution" and at least one "apply_directly"
- [ ] Confirm compressed_summary for each tuple is under 120 tokens (count manually for 3 tuples)
- [ ] Confirm context_extraction correctly identifies decision_category from a vague user query

**Automated test:** eval/test_stage_5.py — 3 queries with known expected differences, asserts differences array is non-empty, asserts similarity_score is between 0 and 1, asserts compressed_summary is under 150 tokens, asserts recommendation is one of the valid enum values

**Definition of Done:** Automated test passes, manual checklist passes for all 3 queries.

**Common mistakes:**
- Scoring similarity by topic alone ("both are about funding") without considering stage and stakes — a seed-stage Indian founder and a Series B US founder facing the same topic are not comparable
- Producing vague differences like "different context" — differences must be specific and named
- Compressing tuples before scoring — score first, then compress

**Never during this stage:**
- Write the Perspective Engine
- Write the clarification node
- Skip context_extraction and hardcode test context — the whole point is that context is extracted from freeform user input

---

## Stage 6 — Perspective Engine + full pipeline assembly

**Goal:** The Perspective Engine generates N named, opinionated, grounded perspectives using the scored and compressed tuples. The full LangGraph graph is assembled and runs end-to-end from user input to structured output.

**Why this stage exists:** This is where all previous stages compose into a working system. The conditional edge (low confidence → clarification) is also built here because it requires the full graph context to function.

**Deliverables:**
- graph/nodes/perspective_engine.py — generates N perspectives, each named, each grounded in a real person and tuple, each with a transferability caveat
- graph/nodes/clarification.py — asks a focused follow-up question when retrieval confidence is below threshold
- graph/nodes/response_assembly.py — formats final output: perspectives array + bias disclosures + transferability scores
- graph/edges.py — confidence threshold logic for the conditional edge
- graph/pipeline.py — assembles and compiles the full LangGraph graph

Output schema from response_assembly:
```json
{
  "perspectives": [
    {
      "person": "Pieter Levels",
      "stance": "string",
      "reasoning": "string",
      "grounded_in": "tuple_id",
      "transferability": { ... },
      "bias_disclosure": "string"
    }
  ],
  "query_context": { ... },
  "low_confidence": false
}
```

**Files expected:**
```
graph/nodes/perspective_engine.py
graph/nodes/clarification.py
graph/nodes/response_assembly.py
graph/edges.py
graph/pipeline.py
```

**Dependencies:** Stage 5 complete.

**Manual verification checklist:**
- [ ] Run 5 queries end-to-end — confirm each returns 2-4 named perspectives, never one blended answer
- [ ] Confirm each perspective names a real person from the corpus (not "a founder says")
- [ ] Confirm each perspective includes a bias_disclosure that is specific (not "this person may be biased")
- [ ] Trigger the clarification node by submitting a vague query ("should I do it?") — confirm it asks a follow-up rather than hallucinating context
- [ ] Confirm the clarification follow-up question is specific and useful, not generic ("can you tell me more?")
- [ ] Run the Groq fallback by temporarily revoking the Gemini key — confirm pipeline still returns output

**Automated test:** eval/test_stage_6.py — 5 queries, asserts perspectives array length >= 2, asserts each perspective has person, stance, reasoning, grounded_in, transferability, and bias_disclosure, asserts no two perspectives have identical stance text, asserts clarification triggers on deliberately vague input

**Definition of Done:** Automated test passes, all 5 manual queries pass checklist, clarification branch verified, Groq fallback verified.

**Common mistakes:**
- Perspective Engine producing one answer split into paragraphs and labelling each paragraph with a person's name — perspectives must be genuinely distinct in stance, not just phrasing
- bias_disclosure being generic ("this is one person's opinion") — it must name the specific bias (e.g. "Levels has never raised VC funding and has a strong prior against it")
- Setting confidence threshold too low — clarification node never triggers — or too high — it triggers on every query. Calibrate manually.

**Never during this stage:**
- Write the API or UI
- Change the tuple schema or profile schema
- Combine pipeline assembly and API wrapper into one session — they are separate stages

---

## Stage 7 — FastAPI backend

**Goal:** The LangGraph pipeline is wrapped in a FastAPI app with a /chat endpoint. It runs locally and is deployable to Railway or Render without code changes.

**Why this stage exists:** The pipeline is not a product until something can call it. This stage creates the API boundary between the pipeline and the UI, and prepares the backend for deployment.

**Deliverables:**
- api/main.py — FastAPI app with /chat POST endpoint, /health GET endpoint, CORS configured for Vercel domain
- api/models.py — Pydantic request and response models
- Deployment config that works for both Railway and Render (Procfile or railway.toml + render.yaml)
- All config read from environment variables — no hardcoded URLs or keys

Request model:
```json
{ "message": "string", "session_id": "string" }
```

Response model:
```json
{ "perspectives": [...], "query_context": {...}, "low_confidence": false }
```

**Files expected:**
```
api/main.py
api/models.py
Procfile
railway.toml
render.yaml
```

**Dependencies:** Stage 6 complete.

**Manual verification checklist:**
- [ ] `uvicorn api.main:app --reload` starts without errors
- [ ] POST /chat with a real query returns valid JSON matching the response model
- [ ] GET /health returns 200
- [ ] CORS allows requests from localhost:5173 (Vite dev) and vercel.app domain
- [ ] Removing GOOGLE_API_KEY from .env causes a clear error message, not a silent failure
- [ ] Response time under 15 seconds for a standard query

**Automated test:** eval/test_stage_7.py — starts the FastAPI app as a subprocess, sends 3 known queries via httpx, asserts response schema, asserts /health returns 200, asserts CORS headers present

**Definition of Done:** Automated test passes, manual checklist passes, app starts cleanly from a fresh environment with only .env populated.

**Common mistakes:**
- Importing the pipeline at module level — this causes slow startup and makes testing hard. Import inside the endpoint function or use lifespan.
- Hardcoding `localhost` anywhere in the code — use environment variables
- Not testing CORS before the frontend stage — CORS bugs are invisible until the browser tries to call the API

**Never during this stage:**
- Build any UI
- Change the pipeline output schema (that would break the Pydantic models and require both to change simultaneously)

---

## Stage 8 — React frontend

**Goal:** A working React UI that calls the backend, displays named perspective cards, and shows transferability badges. Deployable to Vercel.

**Why this stage exists:** This is the user-facing layer. It is built last because every decision about what to display depends on what the backend actually returns.

**Deliverables:**
- ui/ — full React + Vite + Tailwind setup
- ChatInput.jsx — text input, submit button, loading state
- PerspectiveCard.jsx — displays one named perspective with person, stance, reasoning, bias_disclosure
- TransferabilityBadge.jsx — displays similarity score and named differences for one tuple
- App.jsx — layout, state management, API call
- vercel.json — build config and API proxy rule
- VITE_API_URL in Vercel environment variables

**Files expected:**
```
ui/src/App.jsx
ui/src/components/ChatInput.jsx
ui/src/components/PerspectiveCard.jsx
ui/src/components/TransferabilityBadge.jsx
ui/index.html
ui/vite.config.js
vercel.json
```

**Dependencies:** Stage 7 complete and running locally.

**Manual verification checklist:**
- [ ] `vite dev` starts without errors
- [ ] Submit a query — loading state shows while waiting
- [ ] Response displays as separate cards, one per perspective, not as one block of text
- [ ] Each card shows: person name, their stance, reasoning, bias disclosure
- [ ] TransferabilityBadge shows score and at least one named difference
- [ ] Clarification response (low_confidence: true) shows a follow-up question UI, not a perspectives list
- [ ] UI is readable on mobile (375px viewport)
- [ ] Deploy to Vercel — confirm production URL loads and calls backend correctly

**Automated test:** eval/test_stage_8.py — not a browser test, but validates that vercel.json has correct build output config, that VITE_API_URL is referenced in the codebase, and that the response schema from Stage 7 matches what the frontend components expect

**Definition of Done:** Deployed to Vercel, production URL returns real perspectives for a test query, all manual checklist items pass.

**Common mistakes:**
- Displaying perspectives as a single text block — each perspective must be a separate card component
- Calling the backend directly from the browser without the Vercel proxy — this exposes the backend URL and breaks CORS in production
- Building the UI before the backend schema is stable — the UI must be built against the actual Stage 7 response shape, not an assumed one

**Never during this stage:**
- Change the backend response schema
- Add authentication or user accounts (out of scope for v1)
- Use a component library — keep it custom

---

## Stage 9 — Evaluation and faithfulness audit

**Goal:** 20 held-out questions are run through the full pipeline. Faithfulness, disagreement quality, and transferability honesty are audited. Failures are documented and fixed.

**Why this stage exists:** The system can look good in demos while being subtly wrong — generating perspectives that sound like the person but diverge from what they actually wrote. This stage catches that before the project is presented.

**Deliverables:**
- eval/test_questions.json — 20 questions covering: broad queries, narrow queries, edge cases (vague input, Indian context, non-funding decisions, cofounder conflicts)
- eval/run_eval.py — runs all 20 questions, logs full output to eval/results/, generates a summary report
- eval/results/ — one JSON file per question with full pipeline output
- A written audit (eval/audit.md) noting any faithfulness failures and what was fixed

**Files expected:**
```
eval/test_questions.json
eval/run_eval.py
eval/results/*.json
eval/audit.md
```

**Dependencies:** Stage 8 complete.

**Manual verification checklist:**
- [ ] At least 18 of 20 questions return perspectives that are traceable to real tuples
- [ ] No perspective contains a claim that cannot be found in the source corpus
- [ ] At least 15 of 20 questions return genuinely distinct perspectives (not subtle rewordings of the same answer)
- [ ] The 3 most vague questions all trigger the clarification branch
- [ ] The Indian-context question returns a transferability difference flagging geographic mismatch with US-based tuples

**Definition of Done:** 18/20 faithfulness pass, 15/20 disagreement quality pass, audit.md documents all failures and resolutions.

**Common mistakes:**
- Marking a question as passing because the output sounds good without checking it against the source text
- Not including edge cases in the 20 questions — vague input, very specific niche, no-match situation
- Fixing failures by adjusting the prompt without re-running the full eval to confirm the fix did not break other questions

**Never during this stage:**
- Make architectural changes without an ADR entry
- Delete eval/results/ files — they are your evidence of quality

---

## Stage 10 — Production deployment

**Goal:** Frontend on Vercel, backend on Railway or Render, Neo4j on AuraDB free tier, ChromaDB on persistent volume. System runs end-to-end in production with real data.

**Why this stage exists:** Local and deployed are different environments. This stage exists to catch environment-specific bugs before the project is presented or shared.

**Deliverables:**
- Backend deployed to Railway or Render with all environment variables set
- Neo4j AuraDB free tier instance provisioned and seeded with production data
- ChromaDB running on a persistent volume (not in-memory) in production
- VITE_API_URL in Vercel pointing to production backend
- Production smoke test passing

**Manual verification checklist:**
- [ ] Production URL returns a real perspective for a test query end-to-end
- [ ] AuraDB Neo4j Browser shows correct node and edge count
- [ ] Restarting the backend container does not lose ChromaDB data (persistent volume confirmed)
- [ ] /health endpoint returns 200 in production
- [ ] No API keys are visible in Vercel or Railway build logs

**Definition of Done:** Public URL works end-to-end, data persists across restarts, no secrets in logs.

**Never during this stage:**
- Commit production credentials to git
- Use the free AuraDB instance for development (keep dev and prod DBs separate)

---

*Schema and prompts are written generically. The founders domain is v1. Other domains (PhD path, relocation, career decisions) are roadmap — the pipeline does not need to change, only the corpus and extraction prompts.*
