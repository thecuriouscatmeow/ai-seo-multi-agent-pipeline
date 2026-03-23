# Plan v2 — SEO Intelligence Orchestrator Master Plan
Created: 2026-03-12 | Source: SRS.md | Status: Active

## Coverage
- Phase 1: Crawling Layer (Steps 1–4)
- Phase 2: Data Structuring Pipeline (Steps 5–7)
- Phase 3: Analysis Agent Layer (Steps 8–14)
- Phase 4: Opportunity Detection (Steps 15–17)
- Phase 5: Synthesis Agent (Steps 18–20)
- Phase 6: Report Compiler (Steps 21–23)
- Phase 7: QA Agent (Steps 24–26)
- Phase 8: Competitor Change Detection (Steps 27–29)
- Phase 9: Programmatic SEO Generator (Steps 30–32)

## Step Index
| Step | Phase | Description | Status |
|---|---|---|---|
| 1 | 1 | Setup project skeleton + directory architecture | ⬜ |
| 2 | 1 | Implement site_crawler.py with Crawl4AI | ⬜ |
| 3 | 1 | Implement competitor_crawler.py | ⬜ |
| 4 | 1 | Output audit_state.json, tech_metrics.json, site_structure.json | ⬜ |
| 5 | 2 | Define canonical page schema (product, blog, collection) | ⬜ |
| 6 | 2 | Build normalizer pipeline to transform raw crawl → schema | ⬜ |
| 7 | 2 | Validate all pages conform to schema | ⬜ |
| 8 | 3 | Build E-E-A-T Agent → eat_analysis.json | ⬜ |
| 9 | 3 | Build SERP Agent → serp_analysis.json | ⬜ |
| 10 | 3 | Build Entity Agent → entity_gaps.json | ⬜ |
| 11 | 3 | Build Psychology Agent → psychology_analysis.json | ⬜ |
| 12 | 3 | Build Funnel Agent → funnel_analysis.json | ⬜ |
| 13 | 3 | Build base agent class + shared agent interface | ⬜ |
| 14 | 3 | Integration test: all 5 agents run independently | ⬜ |
| 15 | 4 | Build content gap detector logic | ⬜ |
| 16 | 4 | Identify missing query clusters, ingredient pages, comparisons | ⬜ |
| 17 | 4 | Output content_opportunities.json | ⬜ |
| 18 | 5 | Build synthesis_agent.py: merge all agent outputs | ⬜ |
| 19 | 5 | Enforce evidence-citation rule (every action must cite source) | ⬜ |
| 20 | 5 | Output synthesis.json | ⬜ |
| 21 | 6 | Define fixed report template (Page, Problem, Evidence, Rec, Priority) | ⬜ |
| 22 | 6 | Build report compiler → /reports/product_reports/*.md | ⬜ |
| 23 | 6 | Generate competitor_reports and opportunity_reports | ⬜ |
| 24 | 7 | Build qa_agent.py: validate unsupported claims | ⬜ |
| 25 | 7 | Detect contradictions and missing data references | ⬜ |
| 26 | 7 | Re-run synthesis if QA fails | ⬜ |
| 27 | 8 | Build competitor_cache.json diffing system | ⬜ |
| 28 | 8 | Implement change detection (prev vs current) | ⬜ |
| 29 | 8 | Auto-trigger competitive strategy report on change | ⬜ |
| 30 | 9 | Build question cluster identifier | ⬜ |
| 31 | 9 | Build template-based content generator | ⬜ |
| 32 | 9 | Output content_generation_report.md | ⬜ |

## Key Decisions (v2)
- Language: Python
- Crawler: Crawl4AI
- Performance Audits: Lighthouse CLI
- LLM Engines: Gemini / Claude
- Memory: File-based JSON (no database)
- Orchestration: asyncio
- SERP Data: Semrush MCP, SerpAPI, GSC (future phases)
- Philosophy: LLMs never invent data; analysis only on structured evidence

## Changes from v1
- v1 was initialization-only (2 steps)
- v2 now covers the full SRS: 9 phases, 32 steps
