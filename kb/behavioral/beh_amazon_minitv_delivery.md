---
doc_id: beh_amazon_minitv_sso
title: Cross-App One-Click SSO Integration & Caching Trade-Offs — Amazon miniTV
category: behavioral
tech_stack: [Android, Java, Single Sign-On (SSO), Cross-App Authentication, Client Caching]
timeframe: "2022-2024"
---

## Situation & Cross-Team Ambiguity
To increase authenticated viewership and unlock targeted advertising revenue on the Amazon miniTV Android application, we needed to build a seamless One-Click Single Sign-On (SSO) integration with the main Amazon Shopping app. The primary technical challenges involved coordinating authentication token handshakes across two separate Android codebases and resolving state inconsistencies in the "Continue Watching" carousel caused by aggressive in-app client caching across apps.

## Action Taken: Token Handshake, Beta Rollout & Caching Trade-Off
- **Cross-Team Auth Token Handshake:** Collaborated closely with the Amazon Shopping app engineering team to align on token exchange protocols, session state synchronization, and edge-case handling when users switched between apps.
- **Pragmatic Client Caching Trade-Off:** Identified that local in-app caching prevented instantaneous propagation of watch-history updates into the "Continue Watching" carousel immediately after cross-app sign-in. Rather than disabling client caching—which would have degraded UI latency and increased backend read load—made a deliberate engineering trade-off to preserve caching performance while accepting minor transient discrepancies (1–2 carousel cards) until cache refresh.
- **Phased Beta Release:** Validated the integration through a controlled pre-launch beta build, resolving edge-case bugs in automatic token handshakes and carousel synchronization prior to full public rollout.

## Result & Business Impact
- Launched One-Click SSO smoothly across the miniTV Android app with zero critical auth regressions, directly enabling targeted ad personalization and lifting overall organizational revenue.