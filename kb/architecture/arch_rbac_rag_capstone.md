---
doc_id: arch_rbac_rag_capstone
title: Multi-Tenant RBAC Retrieval-Augmented Generation (RAG) Engine
category: architecture
tech_stack: [Python, ChromaDB, Hybrid Search, RRF, Listwise Reranking, Semantic Caching]
timeframe: "2026"
---

## Problem & Multi-Tenant Security Requirements
Standard RAG pipelines fail in multi-tenant enterprise environments in two ways: pure dense vector search misses exact identifiers (such as error codes or internal IDs), and shared semantic caches risk leaking restricted answers across users with different access roles. Built a modular 10-stage Python RAG engine (`rag_capstone.py`) enforcing strict role-based isolation from retrieval through caching.

## End-to-End Retrieval & Guardrail Architecture
- **RBAC-Isolated Semantic Cache:** Partitioned semantic cache lookups by user role (`role_id`) so cached responses only serve users with matching permissions, preventing cross-tenant data leakage while eliminating redundant LLM calls on repeated queries.
- **Pre-Filtered Hybrid Search + RRF:** Applied mandatory metadata filters before combining dense vector embeddings (ChromaDB) and sparse lexical matching via Reciprocal Rank Fusion (RRF), ensuring both exact error codes and semantic paraphrases surface reliably.
- **Single-Batch Listwise Reranking & Parent Resolution:** Scored top candidates in a single structured LLM pass to prune false positives, then resolved winning child chunks to full parent runbooks for complete generation context.
- **XML Prompt-Injection Sandboxing:** Wrapped retrieved documents in explicit `<untrusted_context>` delimiters so adversarial instructions embedded inside indexed documents cannot override system rules.

## Key Engineering Trade-Offs
- **Metadata Pre-Filtering vs. Post-Filtering:** Enforced RBAC filters inside the vector query layer rather than filtering after Top-K retrieval, eliminating Top-K starvation where authorized documents get crowded out by higher-scoring unauthorized chunks.
- **Lineage-Tracked Cache Invalidation:** Indexed cached answers against their contributing `parent_id`s so updating a single runbook selectively purges only affected cache entries rather than flushing the entire cache.