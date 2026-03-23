# Architecture Documentation Index
> Central hub for SEO Intelligence Orchestrator internal implementation details.

## Documentation Modules

| Module | Purpose | Focus |
|---|---|---|
| [01_SYSTEM_OVERVIEW.md](./01_SYSTEM_OVERVIEW.md) | High-Level Vision | Core philosophy, system blocks, and layer relationships. |
| [02_DATA_FLOW_AND_MEMORY.md](./02_DATA_FLOW_AND_MEMORY.md) | Data Journey | `.seo-memory/` schemas, `.seo-context/` templates, and data lifecycle. |
| [03_AGENT_SUBSYSTEM.md](./03_AGENT_SUBSYSTEM.md) | Agent Framework | `BaseAgent` structure, individual agent logic, and shared interfaces. |
| [04_ORCHESTRATION_AND_PIPELINES.md](./04_ORCHESTRATION_AND_PIPELINES.md) | Pipeline Management | `orchestrator.py` logic, phase management, and async orchestration. |
| [05_TECH_STACK_AND_CONVENTIONS.md](./05_TECH_STACK_AND_CONVENTIONS.md) | Engineering Standards | Library usage, naming conventions, and validation protocols. |
| [06_TESTING_ARCHITECTURE.md](./06_TESTING_ARCHITECTURE.md) | Test File Index | All test files, what they cover, shared fixtures, and responsibility boundaries to avoid duplicate checks. |

## Core Principle
**DATA → STRUCTURE → ANALYSIS → SYNTHESIS → INTELLIGENCE → STRATEGY → ACTION**

The LLM operates only on **structured evidence** extracted from crawlers and APIs. It must never invent data. Phases 10-14 add a strategic intelligence layer that transforms synthesis outputs into scored, prioritised, sprint-ready playbooks.

---
*Last updated: 2026-03-17*
