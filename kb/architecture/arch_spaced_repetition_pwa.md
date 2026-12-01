---
doc_id: arch_spaced_repetition_pwa
title: Google Sheets-Backed Spaced-Repetition Revision Tracker PWA
category: architecture
tech_stack: [JavaScript, PWA, Google Sheets API, Spaced Repetition, REST]
timeframe: "2026"
---

## Problem & Scheduling Algorithm
High-volume technical and competitive exam preparation fails without systematic active recall. To prevent forgetting curves without paying for managed database infrastructure, this PWA implements a deterministic spaced-repetition scheduler across Day 0, Day 1, Day 3, Day 7, and Day 30 review intervals.

## Architecture & Storage Trade-Offs
- **Serverless Relational Backing:** Used Google Sheets as a zero-cost, human-inspectable cloud datastore accessed via REST endpoints, allowing both programmatic PWA updates and manual spreadsheet auditing.
- **Queue Prioritization Engine:** On load, the client computes overdue and due-today revision items sorted by interval decay priority so high-risk topics surface first.
- **Trade-Offs Accepted:** Accepted Google Sheets API rate limits (~60 requests/minute) and higher write latency (~300–500ms) in exchange for $0 infrastructure cost, built-in version history, and zero database maintenance for single-user and small-group sharing.

## What I Would Change at 10x Scale
For multi-tenant public usage, I would migrate storage from Google Sheets to PostgreSQL with composite indexes on `(user_id, next_review_date)`, batch state mutations client-side, and add Redis caching for daily review queues.