# 01 System Overview
> High-level architecture and core philosophy of the SEO Intelligence Orchestrator.

## Objective
To build an automated **SEO Intelligence Orchestrator** for Shopify e-commerce sites (e.g., supplements) that transforms raw crawl data into prioritized, evidence-based SEO actions with strategic intelligence and executable playbooks.

## System Philosophy
The system follows a strict linear progression to ensure data integrity and prevent LLM hallucination:

1.  **DATA**: Raw extraction via `Crawl4AI`.
2.  **STRUCTURE**: Normalization into standardized JSON schemas.
3.  **ANALYSIS**: Narrow-context agents (E-E-A-T, SERP, Entity, etc.) evaluate specific metrics.
4.  **SYNTHESIS**: A master agent merges all findings into a unified strategy.
5.  **INTELLIGENCE**: Query universe mapping, market positioning, and growth stage detection.
6.  **STRATEGY**: Impact/effort scoring, quadrant classification, and strategic option generation.
7.  **ACTION**: Executive reports, sprint playbooks, and content generation.

## High-Level Architecture

```text
                ┌────────────────────┐
                │ SEO Orchestrator   │
                │ (Python Controller)│
                └─────────┬──────────┘
                          │
        ┌─────────────────┼─────────────────┐
        │                 │                 │
        ▼                 ▼                 ▼
   Crawling Layer    External Data     Context Layer
 (Site/Competitor)      Sources          (Strategy)
        │                 │                 │
        ▼                 ▼                 ▼
               Structured Data Layer
              (File-based JSON Memory)
                          │
                          ▼
                Analysis Agent Layer
             (5 independent specialist agents)
                          │
                          ▼
                 Synthesis Agent
              (Evidence-based merging)
                          │
                          ▼
            Strategy Intelligence Layer
         (Query → Market → Strategy → Playbook)
                          │
                          ▼
              Executive Report Compiler
           (State / Opportunity / Strategy)
                          │
                          ▼
                   Output Layer
           (Reports, QA, Discovery, Content)
```

## Core Layers

### 1. Crawling Layer
Handles the extraction of HTML, metadata, and technical metrics from target and competitor URLs.
*   **Key Tool**: Crawl4AI
*   **Output**: `audit_state.json`, `tech_metrics.json`

### 2. Structured Data Layer
Acts as the system's "short-term memory." All agents read from and write to this layer using standardized JSON schemas.
*   **Location**: `.seo-memory/`

### 3. Analysis Agent Layer
Independent LLM-powered agents that perform specific audits (e.g., semantic gaps, funnel alignment, customer psychology).
*   **Mandate**: Agents must cite evidence from the Structured Data Layer.

### 4. Synthesis & Reporting Layer
Merges multi-agent findings into a single `synthesis.json` and compiles them into final Markdown reports for end-users.

### 5. Strategy Intelligence Layer (Phases 10-14)
Transforms synthesis outputs into strategic intelligence:
*   **Query Intelligence** (Phase 10): Builds the query universe — seed discovery, intent classification, topic clustering.
*   **Market Intelligence** (Phase 11): Site scorecard, traffic value analysis, competitive positioning, growth stage detection.
*   **Strategy Engine** (Phase 12): Impact/effort scoring, quadrant classification (quick_win / strategic_bet / fill_in / deprioritize), strategic option generation.
*   **Executive Reports** (Phase 13): Three Minto Pyramid–structured reports (state, opportunity, strategy).
*   **Execution Playbook** (Phase 14): Sprint-based task assignment with effort estimates and resource summaries.

---
*Next: [02_DATA_FLOW_AND_MEMORY.md](./02_DATA_FLOW_AND_MEMORY.md)*
