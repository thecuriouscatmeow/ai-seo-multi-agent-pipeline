# Dependency Map
> Check before touching any component. If X changes, rows with X in "Depends On" tell you what breaks.

| Component | Depends On | Files | Phases |
|---|---|---|---|
| Site Crawler | Crawl4AI, asyncio | `crawler/site_crawler.py` | 1 |
| Competitor Crawler | Crawl4AI, asyncio | `crawler/competitor_crawler.py` | 1, 8 |
| JSON Memory | Crawler outputs | `.seo-memory/*.json` | 1–9 |
| Data Normalizer | JSON Memory (audit_state, site_structure) | `structuring/normalizer.py` | 2 |
| E-E-A-T Agent | Normalized data | `agents/eat_agent.py` | 3 |
| SERP Agent | Normalized data, competitor data | `agents/serp_agent.py` | 3 |
| Entity Pre-compute | Normalized data, competitor data, product clusters | `utils/data_prep.py` (→ analysis_prep.json) | 1.5 |
| Entity Subagent | analysis_prep.json | Haiku subagent via `/seo-audit` skill | 2 |
| Psychology Agent | Normalized data | `agents/psychology_agent.py` | 3 |
| Funnel Agent | Normalized data | `agents/funnel_agent.py` | 3 |
| Opportunity Detector | Entity Agent, SERP Agent outputs | `agents/opportunity_detector.py` | 4 |
| Synthesis Agent | All Phase 3 + Phase 4 outputs | `agents/synthesis_agent.py` | 5 |
| Report Compiler | synthesis.json | `reporting/compiler.py` | 6 |
| QA Agent | Report outputs | `agents/qa_agent.py` | 7 |
| Competitor Cache | Competitor Crawler | `.seo-memory/competitor_cache.json` | 8 |
| Programmatic SEO | keyword_bank, content_templates | `generator/programmatic_seo.py` | 9 |
| Orchestrator | All components | `orchestrator.py` | 1–9 |

Last updated: 2026-03-12
