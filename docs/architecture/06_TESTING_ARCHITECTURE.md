# 06 Testing Architecture
> **MANDATORY READ before writing any new test or adding any QA check.**
> Adding a check that already exists at another layer = test debt. This doc prevents that.
> Last updated: 2026-03-15 (session 5)

---

## Pipeline Ownership Map

> Each node shows: what transforms the data → what file owns the test → which QA phase.
> **If a check is already marked at a node, do NOT re-test the same logic downstream.**

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  RAW HTML (live site + competitor URLs)                                         │
│  Source: crawl4ai AsyncWebCrawler                                               │
└───────────────────────┬─────────────────────────────────────────────────────────┘
                        │  extract_page_data()
                        │  Owns: title/meta/H1/H2 detection, seo_issues[], status_code,
                        │        canonical_is_different, robots.txt, security headers,
                        │        flesch_reading_ease, external_links[], media[], schema_markup
                        ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│  audit_state.json  (Ecowell 7 pages)   competitor_cache.json  (9 pages)         │
│  TEST: test_crawler_accuracy.py        TEST: test_competitor_crawler.py         │
│  PHASE: QA-1A                          PHASE: QA-1B                             │
│                                                                                 │
│  ✅ OWNS (do not re-test downstream):                                           │
│     title_too_long · missing_h1 · duplicate_h1 · h1_over_70_chars              │
│     missing_meta_description · meta_description_over_155_chars                 │
│     images_missing_alt · canonical_is_different · blocked_by_robots            │
│     security headers · readability score · URL analysis · status codes         │
└───────────────────────┬─────────────────────────────────────────────────────────┘
                        │  normalize_page() + infer_page_type() + _detect_seo_issues()
                        │  Propagates crawler issues; adds: title_too_short,
                        │  meta_too_long/short, thin_content, missing_og_image,
                        │  schema_missing_on_product; produces CanonicalPage schema
                        ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│  structured_pages.json (all 16)  ecowell_structured.json  competitors/*.json   │
│  TEST: test_normalizer_correctness.py                                           │
│  PHASE: QA-2                                                                    │
│                                                                                 │
│  ✅ OWNS (do not re-test downstream):                                           │
│     title_too_short · meta_description_too_long · meta_description_too_short   │
│     thin_content · missing_og_image · schema_missing_on_product                │
│     FAQ extraction · product data extraction · media deduplication             │
│     infer_page_type() correctness · CanonicalPage schema compliance            │
└───────────────────────┬─────────────────────────────────────────────────────────┘
                        │  5 analysis agents (E-E-A-T, SERP, Entity, Psychology, Funnel)
                        │  Each reads structured_pages.json + context files
                        ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│  eat_analysis.json · serp_analysis.json · entity_gaps.json                     │
│  psychology_analysis.json · funnel_analysis.json                               │
│  TEST: test_phase3_integration.py                                               │
│  PHASE: QA-3A–3E (run in parallel)                                             │
│                                                                                 │
│  ✅ OWNS: agent output keys · evidence citations · score ranges                 │
└───────────────────────┬─────────────────────────────────────────────────────────┘
                        │  opportunity_detector.py
                        ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│  content_opportunities.json                                                     │
│  TEST: test_phase4_opportunity.py · PHASE: QA-4                                │
└───────────────────────┬─────────────────────────────────────────────────────────┘
                        │  synthesis_agent.py
                        ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│  synthesis.json                                                                 │
│  TEST: test_phase5_synthesis.py · PHASE: QA-5                                  │
└───────────────────────┬─────────────────────────────────────────────────────────┘
          ┌─────────────┼──────────────────────────────────┐
          │             │                                  │
          ▼             ▼                                  ▼
  ┌───────────┐  ┌───────────────┐              ┌──────────────────┐
  │ Reports   │  │  QA Agent     │              │ Discovery /      │
  │ .md files │  │  rerun loop   │              │ Change Detector  │
  │ QA-6      │  │  QA-7         │              │ QA-8             │
  └───────────┘  └───────────────┘              └──────────────────┘
          │
          ▼
  ┌─────────────────────────────────────────────────────────────────┐
  │  Programmatic Content Generator                                 │
  │  TEST: test_phase9_generator.py · PHASE: QA-9                  │
  └─────────────────────────────────────────────────────────────────┘

                        │  (from synthesis.json)
                        ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│  query_map.json                                                                │
│  TEST: test_phase10_query_intelligence.py · PHASE: QA-10                      │
│                                                                                │
│  ✅ OWNS: seed collection, intent classification, demand estimation, clustering│
└───────────────────────┬────────────────────────────────────────────────────────┘
                        │  market_intelligence_agent.py
                        ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│  market_intelligence.json                                                      │
│  TEST: test_phase11_market_intelligence.py · PHASE: QA-11                     │
│                                                                                │
│  ✅ OWNS: scorecard aggregation, growth stage detection, traffic value         │
└───────────────────────┬────────────────────────────────────────────────────────┘
                        │  strategy_engine.py
                        ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│  strategy.json                                                                 │
│  TEST: test_phase12_strategy.py · PHASE: QA-12                                │
│                                                                                │
│  ✅ OWNS: impact/effort scoring, quadrant classification, strategic options    │
└───────────────────────┬────────────────────────────────────────────────────────┘
          ┌─────────────┼─────────────┐
          │                           │
          ▼                           ▼
  ┌───────────────────┐    ┌──────────────────────┐
  │ Executive Reports │    │ Execution Playbook   │
  │ 3 × .md files     │    │ execution_playbook   │
  │ QA-13              │    │ .json — QA-14        │
  └───────────────────┘    └──────────────────────┘
```

### Rule: Where to Add a New Check

| Where does the check logically belong? | Add it here | Update this doc |
|---|---|---|
| Raw field detection (title length, H1 presence, status code) | `site_crawler.py` + `test_crawler_accuracy.py` | Mark under QA-1A/1B node above |
| Schema transformation, page type, issue propagation | `normalizer.py` + `test_normalizer_correctness.py` | Mark under QA-2 node above |
| LLM agent reasoning, evidence, scoring | Agent file + `test_phase3_integration.py` | Mark under QA-3 node above |
| Cross-agent synthesis, citation enforcement | `synthesis_agent.py` + `test_phase5_synthesis.py` | Mark under QA-5 node above |
| Report structure / output format | `compiler.py` + `test_phase6_reporting.py` | Mark under QA-6 node above |
| Scoring functions (traffic value, impact, effort, quadrant) | `utils/scoring.py` + `tests/test_scoring.py` | Mark under utils node |
| Query intelligence (seeds, intent, clusters) | `query_intelligence_agent.py` + `test_phase10_query_intelligence.py` | Mark under QA-10 node above |
| Market intelligence (scorecard, growth stage) | `market_intelligence_agent.py` + `test_phase11_market_intelligence.py` | Mark under QA-11 node above |
| Strategy (impact/effort matrix, options) | `strategy_engine.py` + `test_phase12_strategy.py` | Mark under QA-12 node above |
| Executive reports (3 report files) | `compiler_v2.py` + `test_phase13_reporting_v2.py` | Mark under QA-13 node above |
| Playbook (sprints, tasks, hours) | `playbook_generator.py` + `test_phase14_playbook.py` | Mark under QA-14 node above |

---

---

## Data Regeneration Rule

> **Any improvement or bug fix to a source file requires regenerating the downstream data files before running tests or proceeding to the next QA phase.**

| Source changed | Regenerate command | Output files |
|---|---|---|
| `crawler/site_crawler.py` | `python -m crawler.site_crawler` | `.seo-memory/audit_state.json`, `tech_metrics.json`, `site_structure.json` |
| `crawler/competitor_crawler.py` | `python -m crawler.competitor_crawler` | `.seo-memory/competitor_cache.json` |
| `structuring/normalizer.py` or `structuring/schema.py` | `python -m structuring.normalizer` | `.seo-memory/structured_pages.json`, `ecowell_structured.json`, `competitors/*.json` |
| Any analysis agent | Re-run orchestrator or agent directly | Corresponding `.seo-memory/*.json` |
| `utils/scoring.py` | N/A (pure functions, no output files) | Tests only: `tests/test_scoring.py` |
| `agents/query_intelligence_agent.py` | `python orchestrator.py --phase 10` | `.seo-memory/query_map.json` |
| `agents/market_intelligence_agent.py` | `python orchestrator.py --phase 11` | `.seo-memory/market_intelligence.json` |
| `agents/strategy_engine.py` | `python orchestrator.py --phase 12` | `.seo-memory/strategy.json` |
| `reporting/compiler_v2.py` | `python orchestrator.py --phase 13` | `reports/executive/*.md` |
| `agents/playbook_generator.py` | `python orchestrator.py --phase 14` | `.seo-memory/execution_playbook.json` |

---

## Fixture Files (shared across tests)

| File | What it contains | Used by |
|---|---|---|
| `tests/fixtures/benchmark_truth.json` | 16 pages manually annotated with expected title, meta, H1/H2, schema types, seo_issues. Cross-validated crawl4ai + Screaming Frog. Primary QA oracle. | test_crawler_accuracy, test_competitor_crawler, compare_crawlers |
| `tests/fixtures/benchmark_urls.txt` | Flat list of 16 benchmark URLs (7 Ecowell + 9 competitors) | compare_crawlers, Screaming Frog CLI |
| `tests/comparison/sf_output/internal_all.csv` | Screaming Frog CLI export for benchmark URLs. QA-0 snapshot only — not regenerated automatically. | compare_crawlers |
| `.seo-memory/audit_state.json` | Live crawl4ai output for 7 Ecowell pages (35 fields). Re-generated on each full crawl. | test_crawler_accuracy, test_normalizer_correctness |
| `.seo-memory/competitor_cache.json` | Live crawl4ai output for 9 competitor pages. Same 35-field schema. Includes `competitor_domain`, `competitor_name`, `competitor_type`, `product_slug`. | test_competitor_crawler, test_normalizer_correctness |
| `.seo-memory/structured_pages.json` | Normalizer output — all 16 pages (Ecowell + competitors) in `CanonicalPage` schema. | test_normalizer_correctness, test_phase3_integration |
| `.seo-memory/ecowell_structured.json` | Normalizer output — Ecowell-only (7 pages). For Ecowell-scoped agent analysis. | test_phase3_integration |
| `.seo-memory/competitors/{domain}.json` | Per-competitor normalizer output (6 files: aceblend_com, cosmix_in, kapiva_in, organicindia_com, oziva_in, wellbeingnutrition_com). For per-competitor analytics. | test_phase3_integration, future per-competitor QA |

---

## Test Files

### Layer A — Data Extraction

| File | QA Phase | What it tests | Reusable for |
|---|---|---|---|
| `tests/test_crawler_accuracy.py` | QA-1A | **Site crawler correctness.** Output structure (all 35 fields present), ground truth comparison (title, meta, H1, H2, canonical, schema, word_count ±20%), extract_page_data() determinism, Lighthouse graceful fallback, edge cases (no H1, multiple H1, broken schema JSON). 248 pass, 3 skip (JS-rendered schema on kapiva/oziva). | Regression after any crawler change |
| `tests/test_competitor_crawler.py` | QA-1B | **Competitor crawler correctness.** Same field extraction as site crawler but tagged `source=competitor`. H1/H2 vs ground truth, competitor_cache.json write, downstream field injection (competitor_name, competitor_domain, product_slug), robots.txt compliance. | Regression after competitor URL changes |
| `tests/test_serp_service.py` | QA-1B | **SERP service unit tests.** Missing credential handling, request format, result structure, error handling, domain extraction, query budget limits. All unit tests — no live API calls. | Regression after SERP service changes |
| `tests/comparison/compare_crawlers.py` | QA-0 | **crawl4ai vs Screaming Frog parity.** Loads both sources, compares title/meta/H1/canonical field-by-field, detects JS-render divergences, outputs parity report + refreshes benchmark_truth.json. Run manually when SF data needs refresh. | Re-run after major crawler changes to re-verify SF parity |

### Layer B — Transformation

| File | QA Phase | What it tests | Reusable for |
|---|---|---|---|
| `tests/test_normalizer_correctness.py` | QA-2 | **Normalizer + schema pipeline.** 60 tests, 60 pass. CanonicalPage Pydantic schema compliance for all 16 pages (Ecowell + all competitors); `infer_page_type()` — Ecowell path patterns + Shopify competitor paths (fixed: `/products/` on any domain now returns `product`, not `unknown`); FAQ extraction (FAQPage schema path + h4 heuristic path); product data extraction (price, variants, brand, availability, ImageObject handling); media deduplication (URL param stripping); SEO issue detection (propagation tests + 6 new BTS-SF checks); `_clean_bullets()` noise filtering; determinism; validator pass/fail. | Regression after normalizer or schema changes |

### Layer C — Reasoning (Agents)

| File | QA Phase | What it tests | Reusable for |
|---|---|---|---|
| `agents/tests/test_phase3_integration.py` | QA-3A–3E | **All 5 analysis agents.** E-E-A-T, SERP, Entity, Psychology, Funnel agents — each tested for: runs without error, returns expected keys, evidence citations present, scores within valid ranges. Integration test: all 5 agents run sequentially on same structured_pages.json. | Regression after any agent prompt or logic change |
| `agents/tests/test_phase4_opportunity.py` | QA-4 | **Opportunity detector.** Reads synthesis + agent outputs, generates ranked opportunities with evidence citations. | Regression after opportunity detector changes |
| `agents/tests/test_phase5_synthesis.py` | QA-5 | **Synthesis agent.** Merges all analysis JSONs, enforces evidence-citation rule, produces synthesis.json. | Regression after synthesis agent changes |

### Layer C2 — Strategy Intelligence

| File | QA Phase | What it tests | Reusable for |
|---|---|---|---|
| `tests/test_scoring.py` | Utils | **Scoring utilities.** 41 tests: traffic value, intent weights, CTR curve, impact score, effort score, quadrant classification, entity dominance, growth stage boundaries, cluster opportunity score. | Regression after any scoring formula change |
| `agents/tests/test_phase10_query_intelligence.py` | QA-10 | **Query intelligence.** 14 tests: seed extraction from keywords/clusters/opportunities, intent classification (question→informational, "best"→commercial, "login"→navigational), demand estimation, output schema, clustering. | Regression after query intelligence changes |
| `agents/tests/test_phase11_market_intelligence.py` | QA-11 | **Market intelligence.** 7 tests: scorecard aggregation (E-E-A-T score passthrough, page count), growth stage detection, traffic value computation, output schema. | Regression after market intelligence changes |
| `agents/tests/test_phase12_strategy.py` | QA-12 | **Strategy engine.** 7 tests: all actions get impact/effort scores (valid ranges), quadrant classification (valid values), at least 2 strategic options, recommended option validity, early_growth→quick_wins_first mapping. | Regression after strategy engine changes |
| `agents/tests/test_phase13_reporting_v2.py` | QA-13 | **Executive reports.** 4 tests: all 3 reports created, state_report contains scorecard, opportunity_report contains cluster data, strategy_report contains recommendation. | Regression after executive report template changes |
| `agents/tests/test_phase14_playbook.py` | QA-14 | **Playbook generator.** 8 tests: generates 3 sprints, sprint fields present, quick_wins in sprint 1, effort hours match scale, total hours sum correctly, resource summary present, output schema. | Regression after playbook generator changes |

### Layer D — Output

| File | QA Phase | What it tests | Reusable for |
|---|---|---|---|
| `agents/tests/test_phase6_reporting.py` | QA-6 | **Report compiler.** Generates Markdown reports (product, opportunity, competitor) from synthesis.json. Checks file creation, section headings, evidence references. | Regression after report template changes |
| `agents/tests/test_phase7_qa.py` | QA-7 | **QA agent + rerun loop.** Verifies evidence citations, flags hallucinated claims, integrates with orchestrator rerun trigger. | Regression after QA agent changes |
| `agents/tests/test_phase8_discovery.py` | QA-8 | **Competitor discovery.** Reads `brand_competitors` + `product_competitors` from config; validates domain filtering and crawl scoping. | Regression after discovery agent changes |
| `agents/tests/test_phase8_changes.py` | QA-8 | **Change detector.** Compares snapshots across crawl runs, flags meaningful diffs in title/schema/content. | Regression after change detection changes |
| `agents/tests/test_phase9_generator.py` | QA-9 | **Programmatic content generator.** Generates content drafts from product JSON seeds (tier1/2 keywords, blog titles, FAQ leads); falls back to `keyword_bank.md` for non-product pages. | Regression after generator or template changes |

---

## Responsibility Boundaries (avoid double-testing)

The following checks exist at **two layers** — crawler and normalizer. They must NOT be re-tested identically:

| Check | Crawler layer | Normalizer layer | Rule |
|---|---|---|---|
| `title_too_long` / `title_too_short` | `seo_issues[]` in audit_state.json | `_detect_seo_issues()` in normalizer, propagated to `CanonicalPage.seo_issues` | **Crawler:** test raw detection + threshold constants. **Normalizer:** test that issues propagate correctly — do NOT re-test the threshold logic. |
| `missing_h1` / `duplicate_h1` | `seo_issues[]` + `headings.h1` array | `_detect_seo_issues()` | Same rule: normalizer tests check propagation, not re-detection. |
| `missing_meta_description` | `seo_issues[]` | `_detect_seo_issues()` | Same rule. |
| `missing_alt_text` / `missing_alt_attribute` | `media[].missing_alt_text`, `media[].missing_alt_attribute` | `missing_alt_text` issue flag | Crawler owns raw detection. Normalizer owns the issue flag in canonical schema. |
| `canonical_mismatch` | `canonical_is_different: bool` field | `canonical_mismatch` issue flag | Crawler computes it; normalizer propagates it. |

**QA-2 owns exclusively (not in crawler):**
- `title_too_short` — title < 30 chars
- `meta_description_too_long` — meta > 160 chars
- `meta_description_too_short` — meta present but < 70 chars
- `thin_content` — word_count < 300 (non-homepage pages)
- `missing_og_image` — `og:image` absent from og_tags
- `schema_missing_on_product` — product page with no `@type: Product` in schema_markup

---

## `infer_page_type()` URL Contract

Fixed in QA-2 (was hardcoded to `ecowellonline.com`). Now uses `urlparse` — works for any domain.

| URL | Expected `page_type` | Notes |
|---|---|---|
| `https://www.ecowellonline.com/` | `homepage` | |
| `https://www.ecowellonline.com/products/xyz` | `product` | |
| `https://www.ecowellonline.com/blogs/learn/abc` | `blog` | |
| `https://www.ecowellonline.com/collections/xyz` | `collection` | |
| `https://www.ecowellonline.com/pages/about` | `page` | |
| `https://www.ecowellonline.com/policies/refund` | `policies` | |
| `https://wellbeingnutrition.com/products/xyz` | `product` | Shopify store — path-based classification ✅ |
| `https://wellbeingnutrition.com/blogs/health/abc` | `blog` | Shopify store ✅ |
| `https://kapiva.in/` | `homepage` | |
| `https://kapiva.in/blood-sugar/capsules` | `unknown` | Non-Shopify path — expected |

> **Previous behaviour (bug, now fixed):** All competitor URLs returned `unknown` regardless of path, because `infer_page_type()` stripped the path using a hardcoded `ecowellonline.com` split. Any URL that didn't contain that exact string was passed through unchanged (e.g. `https://wellbeingnutrition.com/products/xyz`), and no path prefix matched.

---

## Running All Tests

```bash
cd seo-orchestrator

# Layer A+B (fast, no LLM)
python3 -m pytest tests/ -v

# Layer C+D (requires .env with API keys)
python3 -m pytest agents/tests/ -v

# Full suite (all layers)
python3 -m pytest tests/ agents/tests/ -v

# Single QA phase
python3 -m pytest tests/test_crawler_accuracy.py -v                       # QA-1A
python3 -m pytest tests/test_normalizer_correctness.py -v                 # QA-2
python3 -m pytest agents/tests/test_phase3_integration.py -v              # QA-3A–3E

# Strategy Intelligence tests (no external dependencies)
python3 -m pytest tests/test_scoring.py -v                                # Scoring utils
python3 -m pytest agents/tests/test_phase10_query_intelligence.py -v      # QA-10
python3 -m pytest agents/tests/test_phase11_market_intelligence.py -v     # QA-11
python3 -m pytest agents/tests/test_phase12_strategy.py -v                # QA-12
python3 -m pytest agents/tests/test_phase13_reporting_v2.py -v            # QA-13
python3 -m pytest agents/tests/test_phase14_playbook.py -v                # QA-14

# SF parity check (manual, requires sf_output/internal_all.csv)
python3 tests/comparison/compare_crawlers.py
```

---
*Back to: [Architecture Index](./README.md)*
