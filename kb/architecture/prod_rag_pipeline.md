---
doc_id: arch_prod_rag_pipeline
title: Production Portfolio RAG & Observability Architecture
category: architecture
tech_stack: [Python, FastAPI, Qdrant, Upstash Redis, Gemini API, Docker]
timeframe: "2026"
---

## Problem & Constraints
Standard long-context prompting degrades recall due to the "Lost in the Middle" attention curve and incurs O(N) input token costs on every request. The goal was to engineer a sub-220MB RAM retrieval service capable of sub-1.2s Time-to-First-Token streaming on $0 infrastructure while defending against indirect prompt injection and public API abuse.

## End-to-End Retrieval & Generation Pipeline
Incoming queries undergo input length validation, conditional query rewriting on multi-turn follow-ups, and an Upstash Redis semantic cache check (Cosine Similarity >= 0.93). Cache misses execute parallel Qdrant dense vector search and in-memory BM25 keyword ranking fused via Reciprocal Rank Fusion (k=60), followed by a single-batch listwise LLM reranker and Small-to-Big parent section lookup.

## Key Engineering Trade-Offs
- **Single-Batch Listwise Reranking vs. Parallel Fan-Out:** Scoring top-6 candidates in one structured JSON call avoids tail latency amplification (where 50 parallel calls turn a 1% p99 spike into a ~39.5% request slowdown) and cuts RPM consumption by 6x.
- **External KV Store vs. Vector Payload Bloat:** Storing 2,500-character parent sections in Redis rather than duplicating them inside every 250-character child vector payload reduces storage overhead by ~8x and keeps Qdrant HNSW RAM lean.
- **Cloud Offloading for Container Memory:** Offloading vector search to Qdrant Cloud and embeddings to Gemini API keeps the FastAPI Docker image under 150MB RSS, well within Render's 512MB free-tier ceiling.