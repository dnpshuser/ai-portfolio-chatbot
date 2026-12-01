---
doc_id: play_lld_systems
title: Low-Level Design (GoF Patterns) & Modern C++ Engineering Playbook
category: playbooks
tech_stack: [C++17, C++20, Java, OOP, SOLID, Design Patterns]
timeframe: "2026"
---

## Low-Level Design & Object-Oriented Architecture
Clean Low-Level Design (LLD) separates volatile business rules from core orchestration logic. Having implemented all 23 Gang of Four (GoF) design patterns in Java, my default approach favors composition over inheritance and applies patterns strictly to solve concrete extensibility bottlenecks:
- **Behavioral Extensibility:** Use Strategy and State patterns to eliminate nested conditional branches in workflow engines, pricing rules, and rate limiters.
- **Decoupled Event Flows:** Use Observer and Command patterns to isolate side effects (auditing, cache invalidation, telemetry) from primary transaction paths.
- **Controlled Object Creation:** Use Factory Method, Abstract Factory, and Builder patterns when constructing complex multi-stage configurations or external API clients.
