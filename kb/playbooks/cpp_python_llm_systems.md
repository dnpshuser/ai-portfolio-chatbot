---
doc_id: play_cpp_python_llm_systems
title: Engineering Playbook for C++, Python & Production LLM Systems
category: playbooks
tech_stack: [C++17, C++20, Python, AsyncIO, RAG, Evals]
timeframe: "2026"
---

## Low-Latency Systems & Concurrency Principles
In performance-critical services, predictable tail latency matters more than average throughput. Whether writing Modern C++ (C++17/20) or async Python backends, every network boundary requires explicit timeouts, bounded concurrency, and backpressure so one slow downstream call cannot exhaust worker threads or connection pools.

## Production AI & RAG Engineering Standards
- **Retrieval Before Prompts:** Fix bad answers by inspecting retrieved chunks and BM25/dense rank fusion first rather than endlessly tweaking prompt wording.
- **Automated Regression Gates:** Every pipeline change must be benchmarked against a golden dataset measuring Context Relevance, Faithfulness, and Answer Relevance alongside negative-constraint refusal accuracy.
- **Defense in Depth:** Untrusted retrieved documents must always be sandboxed in explicit XML tags (`<untrusted_context>`) so embedded instructions cannot hijack system behavior.