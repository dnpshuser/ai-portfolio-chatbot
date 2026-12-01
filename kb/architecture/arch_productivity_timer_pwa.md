---
doc_id: arch_productivity_timer_pwa
title: Nested Category Productivity Stopwatch Progressive Web App
category: architecture
tech_stack: [JavaScript, HTML5, CSS3, PWA, Service Workers, GitHub Pages]
timeframe: "2026"
---

## Problem & Product Constraints
Standard Pomodoro timers only track flat single-session countdowns and lose context across multi-domain daily schedules. The goal was to build a zero-latency, offline-first Progressive Web App (PWA) capable of tracking nested time allocations across four primary life domains—Sleep, Productivity, Mandate, and Leisure—with zero recurring hosting costs.

## Architecture & State Management
- **Client-Side State Engine:** Implemented an event-driven timer state machine in vanilla JavaScript that prevents drift across browser tab throttling by computing elapsed durations from monotonic `Date.now()` timestamps rather than relying on `setInterval` tick counts.
- **Offline-First PWA Layer:** Configured a Web App Manifest and Service Worker caching strategy so the app installs natively on desktop and mobile devices and operates reliably without network connectivity.
- **Zero-Cost Static Deployment:** Hosted directly on GitHub Pages (`dnpshuser/productivity-timer`) with local browser storage (`localStorage`) for instant read/write persistence and JSON export/import backups.

## What I Would Change at 10x Scale
To support cross-device real-time sync for thousands of users, I would introduce an append-only event log (`TIMER_STARTED`, `TIMER_PAUSED`, `CATEGORY_SWITCHED`) synced to a lightweight backend (FastAPI + PostgreSQL) using idempotency keys and last-write-wins conflict resolution.