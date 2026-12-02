# AI Portfolio Assistant — Production Hybrid RAG System

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Vercel-000000?style=flat&logo=vercel)](https://ai-portfolio-chatbot-frontend.vercel.app)
[![API Status](https://img.shields.io/badge/API-Render%20Docker-46E3B7?style=flat&logo=render)](https://sunny-ai-portfolio-api.onrender.com/health)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-SSE%20Streaming-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An end-to-end Retrieval-Augmented Generation (RAG) portfolio assistant built to answer technical, architectural, and behavioral questions grounded strictly in a curated knowledge base of **22 engineering documents (225 indexed chunks)**—complete with inline source citations, Upstash Redis semantic caching, and a real-time **Inspect RAG Pipeline (X-Ray)** telemetry drawer.

---

## Architecture

```text
User Query ──► FastAPI (/api/chat/stream) ──► Rate Limiter & Conversational Query Rewriter
                                                            │
                                                            ▼
                                               Upstash Redis Semantic Cache
                                                 ├── HIT  ──► Stream Cached Answer (SSE)
                                                 └── MISS ──► Hybrid Search (Qdrant Dense + BM25 RRF)
                                                                     │
                                                                     ▼
                                                             Parent Section Hydration
                                                                     │
                                                                     ▼
                                                             LLM Reranker (Threshold >= 5/10)
                                                                     │
                                                                     ▼
                                                       Gemini Streaming Generator + [doc_id] Citations
                                                                     │
                                                                     ▼
                                                      Cache Populate + SSE Token & X-Ray Telemetry

```

### Key Engineering Highlights

* **Hybrid Retrieval with Reciprocal Rank Fusion (RRF):** Combines dense semantic vector search (Qdrant Cloud) with sparse lexical matching (BM25) to capture both conceptual intent and exact technical identifiers (e.g., `RRF`, `C++17`, `miniTV`, `1P Privacy`).
* **Parent-Child Chunking:** Indexes granular child chunks for high-precision vector matching while hydrating full parent Markdown sections (`parents_snapshot.json`) so the generator reasons over complete architectural context.
* **LLM Reranking & Grounded Citations:** Scores retrieved parent sections on a `0–10` relevance scale, filters out low-confidence noise (`< 5/10`), and enforces inline `[doc_id]` source citations on factual claims.
* **Semantic Caching & Rate Limiting:** Uses Upstash Redis to serve semantically similar repeat queries directly from cache (`CACHE HIT` with cosine similarity telemetry) alongside per-IP request throttling.
* **Zero-Framework Streaming UI with X-Ray Observability:** Built with Vanilla JS, semantic CSS design tokens (instant Dark/Light theme switching), and Server-Sent Events (`SSE`) streaming. Every response includes an interactive **Inspect RAG Pipeline** drawer exposing the rewritten standalone query, cache hit/miss similarity, stage-by-stage latencies (`Rewrite`, `Cache`, `Hybrid RRF`, `Rerank`, `TTFT`, `Total`), and ranked parent sources.
* **Hash-Tracked Incremental Ingestion:** Tracks SHA file digests in `ingest_manifest.json` so re-running ingestion updates only modified knowledge base documents in Qdrant Cloud.

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | Vanilla JavaScript (ES Modules), HTML5, Semantic Token CSS (Dark/Light mode), Custom SVGs, SSE Stream Parser |
| **Backend API** | Python 3.11+, FastAPI, Uvicorn, Pydantic, Server-Sent Events (`SSE`), `uv` |
| **LLM & Embeddings** | Google Gemini API (Query Rewriting, Embeddings, LLM Reranking, Streaming Generation) |
| **Vector & Lexical Search** | Qdrant Cloud (`portfolio_kb` collection), BM25 Corpus Index, Reciprocal Rank Fusion (RRF) |
| **Caching & Protection** | Upstash Redis (Semantic Cache + Rate Limiter) |
| **Evaluation & Infra** | Custom Golden Dataset Evaluator (`eval/run_eval.py`), Docker, Render (Backend), Vercel (Frontend) |

---

## Repository Structure

```text
ai-portfolio-rag/
├── backend/
│   ├── main.py              # FastAPI app, CORS, /health & /api/chat/stream SSE endpoints
│   ├── retriever.py         # Query rewriting, Qdrant + BM25 RRF fusion, parent hydration, reranking
│   ├── generator.py         # Grounded Gemini streaming generation with [doc_id] citations
│   ├── cache.py             # Upstash Redis semantic cache lookup & persistence
│   ├── rate_limiter.py      # Sliding-window API rate limiting
│   ├── clients.py           # Singleton Gemini, Qdrant, and Redis client initializers
│   ├── config.py            # Environment-driven configuration settings
│   └── schemas.py           # Request, response, and X-Ray trace Pydantic models
├── ingestion/
│   ├── ingest.py            # Hash-based incremental ingestion CLI
│   ├── parser.py            # Markdown frontmatter & parent-child section splitter
│   └── storage.py           # Qdrant upsert + BM25 & parent snapshot serialization
├── kb/                      # 22 curated Markdown docs (architecture, experience, behavioral, playbooks, FAQ)
├── eval/
│   ├── golden_dataset.json  # Benchmark Q&A pairs with expected source citations
│   └── run_eval.py          # Automated retrieval & citation accuracy evaluation runner
├── frontend/
│   ├── index.html           # Anti-flicker theme boot script & semantic layout
│   ├── styles.css           # Design-token stylesheet (Dark default + Light theme)
│   ├── app.js               # SSE stream consumer, conversation history, health polling
│   ├── xray.js              # Markdown/citation badge parser & Inspect RAG Pipeline drawer
│   └── assets/              # Standalone brand logo, sun, and moon SVGs
├── Dockerfile               # Production container image for Render
└── pyproject.toml           # Project dependencies managed via uv

```

---

## Local Development

### 1. Configure Environment Variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key
QDRANT_URL=[https://your-cluster.qdrant.io](https://your-cluster.qdrant.io)
QDRANT_API_KEY=your_qdrant_api_key
UPSTASH_REDIS_REST_URL=[https://your-instance.upstash.io](https://your-instance.upstash.io)
UPSTASH_REDIS_REST_TOKEN=your_upstash_token
FRONTEND_ORIGIN=http://localhost:3000

```

### 2. Install Dependencies & Ingest Knowledge Base

```bash
uv sync
uv run python -m ingestion.ingest

```

### 3. Run Backend & Frontend

```bash
# Terminal 1: Start FastAPI backend on port 8000
uv run uvicorn backend.main:app --reload --port 8000

# Terminal 2: Serve static frontend on port 3000
python -m http.server 3000 -d frontend

```

### 4. Run Evaluation Suite

```bash
uv run python -m eval.run_eval

```

```

---
