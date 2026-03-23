# Phase 5 — Synthesis Agent
Plan: v2 | Steps: 18–20 | Status: ✅ Complete

## Tasks
- [x] **Step 18** — Build `synthesis_agent.py`: merge outputs from all Phase 3 agents + Phase 4
- [x] **Step 19** — Enforce evidence-citation rule (every recommendation must cite ≥1 source)
- [x] **Step 20** — Output `synthesis.json`

## Key Files
- `agents/synthesis_agent.py`
- `.seo-memory/synthesis.json`

## Definition of Done
Every recommendation cites at least one evidence source (agent output + data point).

## Notes
- This is the brain of the system: it converts raw analysis into prioritized actions.
- Must read: `eat_analysis.json`, `serp_analysis.json`, `entity_gaps.json`, `psychology_analysis.json`, `funnel_analysis.json`, `content_opportunities.json`.
