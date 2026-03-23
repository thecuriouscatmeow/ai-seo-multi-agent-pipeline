# Phase 3 — Analysis Agent Layer
Plan: v2 | Steps: 8–14 | Status: ⬜ Not started

## Tasks
- [x] **Step 8** — Build E-E-A-T Agent (expertise signals, trust indicators, references, credibility) → `eat_analysis.json`
- [x] **Step 9** — SERP analysis (competitor headings, content coverage, missing sections) → `serp_analysis.json` — handled by Haiku subagent in `/seo-audit` Layer 2
- [x] **Step 10** — Build Entity Agent (semantic entities, entity gap vs competitors) → `entity_gaps.json`
- [x] **Step 11** — Build Psychology Agent (benefit clarity, problem framing, CTA, readability) → `psychology_analysis.json`
- [x] **Step 12** — Build Funnel Agent (ToFu, MoFu, BoFu content evaluation) → `funnel_analysis.json`
- [x] **Step 13** — Build base agent class + shared agent interface
- [x] **Step 14** — Integration test: Entity, Psychology, Funnel agents run independently on sample data (SERP tested via subagent path in QA-3B)

## Key Files
- `agents/eat_agent.py`
- `agents/entity_agent.py`
- `agents/psychology_agent.py`
- `agents/funnel_agent.py`
- `agents/base_agent.py`

## Notes
- Agents operate **independently with narrow context** (SRS §3).
- Each agent reads structured data only; **no raw HTML**.
- LLMs used here but constrained to structured evidence.
