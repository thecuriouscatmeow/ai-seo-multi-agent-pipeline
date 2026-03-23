# Development Status
Last updated: 2026-03-17 (session 10) | Active Plan: QA_14_03_2026

## Resume Point
```
Project Status: 🔧 Intelligence Features Wired
Active Plan: plans/QA_14_03_2026/plan_qa.md
Next: Run /seo-audit to validate full pipeline, then QA-3A–3E
```

## Intelligence Features: Domain Classifier + Editorial Crawl + PAA Enrichment (2026-03-17, session 10)
- **`utils/domain_classifier.py`** (new) — Pure-function domain classifier. `classify_domain(domain, snippets) -> "healthcare" | "ecommerce" | "brand"`. Uses known-domain allowlists + signal counting (≥2 signals threshold for fallback classification).
- **`CompetitorDiscoveryAgent`** — Removed healthline/webmd/mayoclinic/medicalnewstoday from `noise_domains`; they are now discovered and classified instead of silently discarded. Each `top_discoveries` entry gains `domain_type` field. Fixed `www.`-prefix normalization so noise filter fires correctly for `www.amazon.com` etc.
- **`CompetitorCrawler`** — Added `crawl_editorial_competitors()`: reads `discovered_competitors.json`, crawls top-3 example URLs per `editorial`/`healthcare` domain, tags pages `competitor_type: "editorial"`. Added `_append_competitor_cache()` with URL-based deduplication. Main `crawl_competitors()` now calls editorial crawl after brand/product crawl.
- **`QueryIntelligenceAgent`** — Added `_fetch_paa_data()` using `SERPService.batch_search()` for concurrent SERP calls (up to `query_budget`). Wired into `run()`: populates `query_map.json.question_graph` with real PAA data via existing `build_question_graph()`. Guarded by `SERPER_API_KEY` — missing key returns empty graph, no crash.
- **New docs** — `seo-orchestrator/docs/architecture/03_AGENT_SUBSYSTEM.md` and `seo-orchestrator/docs/KNOWN_ISSUES.md` created with SemRush future-replacement note and editorial classifier design gap.

## Context Document Bug Fixes + Product Template (2026-03-17, session 9)
- **`QueryIntelligenceAgent._collect_seeds()`** — fixed wrong key `"keywords"` → now iterates `tier1`/`tier2`/`tier3_summary.examples`/`long_tail_clusters.*.examples` matching actual JSON structure
- **`QueryIntelligenceAgent` known_volumes** — fixed `"volume"` key → `vol_india` / `vol`; demand scoring now uses real search volumes instead of always returning `"low"`
- **`QueryIntelligenceAgent._extract_cluster_keywords()`** — new recursive walker replacing flat iteration; correctly traverses deeply nested `{slug}_keyword_clusters.json`
- **`MarketIntelligenceAgent` known_volumes** — same tier1/tier2/vol_india fix as QI agent; traffic value analysis now uses real volumes
- **`MarketIntelligenceAgent._compute_competitive_positioning()`** — fixed nonexistent keys `our_entity_count`/`competitor_entity_count`; now derives entity counts from `entity_gaps.json` + competitor keyword count from `competitor_profiles.json`
- **`extractors.extract_entities_from_clusters()`** — added 4 missing sections: `benefit_messaging.secondary_benefits`, `use_case_timing.*`, `audience_segments.*`, `comparative_keywords.safe_comparisons`; entity vocabulary for Diabevita now covers all keyword-rich sections
- **`ProgrammaticGenerator._extract_seeds_from_product_json()`** — now also seeds from `ingredient_pages.pages[].target_keywords` (was only reading blog_posts titles)
- **Test fixtures** — `test_phase10_query_intelligence.py` fixtures updated to match real JSON structure (tier1/tier2 + nested clusters)
- **`.seo-context/_template/`** — created 9-file template folder (8 JSON + README) with exact key names and placeholder values for new product onboarding; key names match what agents read (`vol_india`, `vol`, `keyword`, `kw`)
- All 64 tests pass (test_phase9_generator.py excluded — pre-existing google SDK import issue unrelated to changes)

## E-E-A-T Rubric + eat_agent.py Removal (2026-03-17)
- `eat_agent.py` deleted — heuristic wrapper superseded by LLM subagent path
- `EEATAgent` import removed from `orchestrator.py` and `agents/__init__.py`
- SKILL.md section 2.1: E-E-A-T subagent now uses structured gap schema with `dimension`, `current_score`, `current_state`, `action`, `expected_score_after_action`, `sequence_priority`, `re_evaluate_days`
- Plugin rubric architecture established: `eeat_health_supplements.md` is first rubric file
- Scoring sequence enforced: Trust → Expertise → Experience → Authoritativeness
- Expansion roadmap documented in `plans/general_expansion_roadmap.md`

## Subagent Orchestration Refactor (2026-03-15)
- `/seo-audit` skill created — replaces broken heuristic agents with LLM-powered subagents
- `utils/extractors.py` — consolidated computational functions from 5 agents
- `utils/data_prep.py` — pre-computation pipeline (entities, readability, funnel, headings)
- Python agent wrappers simplified to import from extractors.py (21/21 tests pass)
- Resolves: SynthesisAgent concat bug, QA infinite loop, E-E-A-T negation blindness, missing funnel data

## Build Phase Summary (plan_v2 — Complete)
| Ph | Name | Status | Steps | Done |
|---|---|---|---|---|
| 1 | Crawling Layer | ✅ | 1–4 | 4/4 |
| 2 | Data Structuring | ✅ | 5–7 | 3/3 |
| 3 | Analysis Agents | ✅ | 8–14 | 7/7 |
| 4 | Opportunity Detection | ✅ | 15–17 | 3/3 |
| 5 | Synthesis Agent | ✅ | 18–20 | 3/3 |
| 6 | Report Compiler | ✅ | 21–23 | 3/3 |
| 7 | QA Agent | ✅ | 24–26 | 3/3 |
| 8 | Competitor Detection | ✅ | 27–29 | 3/3 |
| 9 | Programmatic SEO | ✅ | 30–32 | 3/3 |

## QA Verification Summary (plan QA_14_03_2026 — Active)
| Phase | Name | Layer | Status |
|---|---|---|---|
| QA-0 | Ground Truth Benchmark | Setup | ✅ |
| QA-1A | Site Crawler Validation | A: Data | ✅ |
| QA-1B | Competitor + SERP Validation | A: Data | ✅ |
| QA-2 | Normalizer + Schema | B: Transform | ✅ |
| QA-3A | E-E-A-T Agent | C: Reasoning | ⬜ |
| QA-3B | SERP Agent | C: Reasoning | ⬜ |
| QA-3C | Entity Agent | C: Reasoning | ⬜ |
| QA-3D | Psychology Agent | C: Reasoning | ⬜ |
| QA-3E | Funnel Agent | C: Reasoning | ⬜ |
| QA-4 | Opportunity Detector | C: Reasoning | ⬜ |
| QA-5 | Synthesis Agent | C: Reasoning | ⬜ |
| QA-6 | Report Compiler | D: Output | ⬜ |
| QA-7 | QA Agent + Loop Fix | D: Output | ⬜ |
| QA-8 | Competitor Intelligence | D: Output | ⬜ |
| QA-9 | End-to-End Smoke Test | All | ⬜ |

## Parallelism Guide
```
Can run simultaneously:
  QA-1A + QA-1B (both are data extraction validation)
  QA-3A + QA-3B + QA-3C + QA-3D + QA-3E (all agent tests independent)
  QA-6 + QA-7 + QA-8 (all depend on QA-5, not on each other)

Must be sequential:
  QA-0 → QA-1A → QA-2 → QA-3* → QA-4 → QA-5 → QA-9
```

## Known Blockers
- QA-9 requires all previous phases complete
- See KNOWN_ISSUES.md for bug list
