---
doc_id: beh_data_driven_prioritization
title: Data-Driven Feature Scoping & Lean Delivery — Amazon miniTV Desktop
category: behavioral
tech_stack: [React, JavaScript, Telemetry, Product Analytics, Frontend Architecture]
timeframe: "2022-2024"
---

## Situation & Ambiguity
When scaling Amazon miniTV to Desktop browsers, a lean team of three engineers had to build out a full-featured web experience from scratch while deciding which discovery and playback features would deliver the highest viewer engagement without bloating initial delivery timelines.

## Action Taken: Telemetry-First Scoping & Iterative Execution
- **Replacing Guesswork with Impression Metrics:** Instead of debating UI layouts and thumbnail choices subjectively, implemented client-side impression metrics tracking to measure real customer engagement across thumbnail cards, giving product and engineering concrete data on what attracted clicks.
- **Prioritizing High-Leverage Discovery Flows:** Focused engineering effort on core viewing journeys—main-page carousels, responsive player controls, and the Desktop NextUp recommendation card—while keeping the architecture modular so new discovery widgets could ship incrementally.

## Result & Engineering Takeaway
- The Desktop experience scaled to contribute roughly **40% of overall miniTV streams**, and the **NextUp card alone increased streams by 8–9%**.
- Reinforced that under ambiguous product requirements, shipping lightweight instrumentation early lets real user behavior—rather than opinions—guide engineering prioritization.