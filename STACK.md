# STACK.md

> Living document tracking the current state of every tool and dependency in the project.

---

## 1. Environment

| Item | Value |
|---|---|
| Python version | 3.11+ |
| Node version | TBD |
| Package manager | uv |
| OS | your OS here |

---

## 2. Dependencies (Python)

| Package | Version | Purpose | Stage introduced |
|---|---|---|---|
| langgraph | 1.2.9 | Orchestration — nodes, conditional edges, branching | 0 |
| langchain | 1.3.13 | LLM orchestration utilities | 0 |
| langchain-google-genai | 4.2.7 | Gemini integration for LangChain/LangGraph | 0 |
| chromadb | 1.5.9 | Vector storage and similarity search | 0 |
| google-genai | 2.11.0 | Gemini Flash + text-embedding-004 client (google-generativeai is deprecated) | 0 |
| neo4j | 6.2.0 | Graph DB client | 0 |
| fastapi | 0.139.0 | Backend API layer | 0 |
| uvicorn | 0.51.0 | ASGI server for FastAPI | 0 |
| python-dotenv | 1.2.2 | Environment variable management | 0 |
| httpx | 0.28.1 | HTTP client for tests | 0 |
| groq | 1.5.0 | Groq llama-3.1-8b-instant fallback client | 0 |

---

## 3. Dependencies (Frontend)

| Package | Version | Purpose | Stage introduced |
|---|---|---|---|
| react | TBD | UI library | TBD |
| react-dom | TBD | React DOM renderer | TBD |
| vite | TBD | Frontend build tool / dev server | TBD |
| tailwindcss | TBD | Styling | TBD |

---

## 4. External services

| Service | Purpose | Free tier | Local dev tool | Prod tool | Status |
|---|---|---|---|---|---|
| Gemini API | LLM generation, extraction, scoring, embeddings | Yes | google-generativeai client | google-generativeai client | verified |
| Groq API | Fallback LLM generation | Yes | groq client | groq client | verified |
| ChromaDB | Vector storage and similarity search | Yes (self-hosted) | Local instance | Persistent volume | verified |
| Neo4j | Graph DB — belief relationships, CONTRADICTS edges | Yes (AuraDB free tier) | Neo4j Desktop | AuraDB free tier | verified |
| LangGraph | Orchestration — nodes, conditional edges | — | local | — | verified |
| FastAPI | Backend API | — | local uvicorn | Railway or Render | verified |
| Vercel | Frontend hosting | Yes | — | Frontend deploy | not started |
| Railway | Backend hosting (candidate) | Yes | — | Backend deploy (TBD) | not started |
| Render | Backend hosting (candidate) | Yes | — | Backend deploy (TBD) | not started |

---

## 5. API models in use

| Model | Provider | Used for | Fallback |
|---|---|---|---|
| gemini-1.5-flash | Google | Generation, extraction, scoring | groq fallback |
| gemini-3.1-flash-lite | Google | pipeline runtime — all LangGraph nodes | gemini-2.5-flash (quality fallback) |
| text-embedding-004 | Google | Embeddings | none |
| llama-3.1-8b-instant | Groq | Fallback generation | none |

> **Known issue (Stage 0, [DATE]):** gemini-1.5-flash has been fully retired by Google (404 Not Found on generateContent) and is no longer usable. hello_gemini.py and eval/test_stage_0.py currently use gemini-2.5-flash as a working substitute. This table still reflects the CLAUDE.md spec; CLAUDE.md needs an explicit update/ADR entry before this is treated as final.

---

## 6. Known constraints

- All services must have a free tier — no paid plans
- Backend must be deployable to both Railway and Render without code changes
- Frontend is locked to Vercel
- Neo4j AuraDB free tier for production (1 free instance)
- ChromaDB must use persistent volume in production, not in-memory

---

## 7. Status key

Legend for status values used in the tables above:

- **not started** — nothing has been done yet
- **installed** — dependency or tool is installed but not yet configured
- **configured** — set up and connected, but not yet verified working
- **verified** — confirmed working in local/dev environment
- **deployed** — live in production
