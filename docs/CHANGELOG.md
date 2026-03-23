# Changelog
> Append-only. One line per atomic change. Newest entries at top.
> Format: `[DATE] PhN StN — description | files`

---

## 2026-03-18 (session 11 — Entity Agent Python Path Deletion)
- `[2026-03-18]` Deletion — `agents/entity_agent.py` removed; all mechanical computation (vocabulary building, regex entity matching, competitor pool, gap detection, frequency counting) already in `utils/data_prep.py`; Haiku subagent performs qualitative relevance filtering | agents/entity_agent.py
- `[2026-03-18]` Feature — `utils/data_prep.py`: added `top_by_frequency` pre-computation (regex occurrence counting per found entity, top 10 by frequency) to `analysis_prep.json` per-page output | utils/data_prep.py
- `[2026-03-18]` Refactor — `orchestrator.py` `run_phase_3()`: removed EntityAgent import; phase 3 now runs 2 Python agents (Psychology, Funnel) | orchestrator.py
- `[2026-03-18]` Refactor — `agents/__init__.py`: removed EntityAgent import and __all__ entry | agents/__init__.py
- `[2026-03-18]` Refactor — `agents/tests/test_phase3_integration.py`: removed TestEntityAgent class; updated TestAllAgentsIntegration to 2-agent set | agents/tests/test_phase3_integration.py
- `[2026-03-18]` Docs — Updated architecture/03_AGENT_SUBSYSTEM.md, architecture/04_ORCHESTRATION_AND_PIPELINES.md, DEPENDENCY_MAP.md, QA-3C_entity_agent.md, plan_qa.md to reflect entity agent deletion | docs/

---

## 2026-03-17 (session 10 — Intelligence Features: Domain Classifier, Editorial Crawl, PAA Enrichment)
- `[2026-03-17]` Feature — Created `utils/domain_classifier.py`: pure-function module classifying domains as `healthcare`/`ecommerce`/`brand` via known-domain lists + signal counting (≥2 threshold) | seo-orchestrator/utils/domain_classifier.py
- `[2026-03-17]` Feature — `agents/competitor_discovery.py`: removed healthline/webmd/mayoclinic/medicalnewstoday from noise_domains; added `domain_type` classification per discovered entry via `classify_domain()`; fixed `www.`-prefixed domain normalization in noise filter | seo-orchestrator/agents/competitor_discovery.py
- `[2026-03-17]` Feature — `crawler/competitor_crawler.py`: added `crawl_editorial_competitors()` (reads `discovered_competitors.json`, crawls top-3 URLs per editorial/healthcare domain, tags `competitor_type: "editorial"`); added `_append_competitor_cache()` (deduplicates by URL); `crawl_competitors()` calls editorial crawl after brand/product crawl | seo-orchestrator/crawler/competitor_crawler.py
- `[2026-03-17]` Feature — `agents/query_intelligence_agent.py`: added `_fetch_paa_data()` using `SERPService.batch_search()` (concurrent); wired into `run()` to populate `question_graph` via `build_question_graph()`; guarded by `SERPER_API_KEY`; respects `query_budget` config; moved `import json` to top level | seo-orchestrator/agents/query_intelligence_agent.py
- `[2026-03-17]` Docs — Created `seo-orchestrator/docs/architecture/03_AGENT_SUBSYSTEM.md` and `seo-orchestrator/docs/KNOWN_ISSUES.md` with SemRush note and editorial classifier gap | seo-orchestrator/docs/

## 2026-03-17 (session 9 — Context Document Bug Fixes + Product Template)
- `[2026-03-17]` Bugfix — `agents/query_intelligence_agent.py` `_collect_seeds()`: fixed wrong key `"keywords"` → iterates `tier1`/`tier2`/`tier3_summary.examples`/`long_tail_clusters.*.examples`; added `_extract_cluster_keywords()` static recursive walker for nested cluster JSON; fixed known_volumes from `"volume"` → `vol_india`/`vol` | agents/query_intelligence_agent.py
- `[2026-03-17]` Bugfix — `agents/market_intelligence_agent.py`: same `keywords`/`volume` key fix for known_volumes; `_compute_competitive_positioning()` replaced nonexistent `our_entity_count`/`competitor_entity_count` keys with entity counts derived from `entity_gaps.json` + competitor keyword count from profiles; added `entity_gaps.json` to evidence_sources | agents/market_intelligence_agent.py
- `[2026-03-17]` Bugfix — `utils/extractors.py` `extract_entities_from_clusters()`: added 4 missing sections: `benefit_messaging.secondary_benefits`, `use_case_timing.*`, `audience_segments.*`, `comparative_keywords.safe_comparisons` | utils/extractors.py
- `[2026-03-17]` Bugfix — `generator/programmatic_generator.py` `_extract_seeds_from_product_json()`: now also seeds from `ingredient_pages.pages[].target_keywords` (was only reading blog_posts titles) | generator/programmatic_generator.py
- `[2026-03-17]` Tests — `test_phase10_query_intelligence.py` fixtures updated to match real tier1/tier2/nested-cluster structure; 64/64 tests pass | agents/tests/test_phase10_query_intelligence.py
- `[2026-03-17]` Feature — Created `.seo-context/_template/`: 8 JSON templates + README for new product onboarding; key names match agent-expected fields exactly (`vol_india`, `vol`, `keyword`, `kw`, `keywords`) | .seo-context/_template/*

## 2026-03-17 (session 8 — E-E-A-T Rubric + eat_agent.py Deletion)
- `[2026-03-17]` Delete — `eat_agent.py` removed; heuristic keyword-counting agent fully superseded by LLM subagent path | agents/eat_agent.py
- `[2026-03-17]` Refactor — Removed `EEATAgent` import + phase 3 entry from `orchestrator.py` and `agents/__init__.py`; removed `TestEEATAgent` class and `EEATAgent` from `TestAllAgentsIntegration` in `test_phase3_integration.py` | orchestrator.py, agents/__init__.py, agents/tests/test_phase3_integration.py
- `[2026-03-17]` Feature — SKILL.md section 2.1: E-E-A-T subagent now reads `eeat_health_supplements.md` rubric before scoring; `gaps[]` schema replaced with structured objects (`dimension`, `current_score`, `current_state`, `action`, `expected_score_after_action`, `sequence_priority`, `re_evaluate_days`); Trust→Expertise→Experience→Authoritativeness sequence enforced | ~/.claude/skills/seo-audit/SKILL.md
- `[2026-03-17]` Feature — Created `seo-orchestrator/.seo-context/rubrics/eeat_health_supplements.md`: plugin-style rubric with exact 0-10 score definitions for Trust, Expertise, Experience, Authoritativeness
- `[2026-03-17]` Docs — Created `docs/plans/general_expansion_roadmap.md`: vision + architecture principle for multi-domain expansion; hardcode pipeline, externalize domain knowledge into rubric files
- `[2026-03-17]` Docs — Updated INDEX.md (expansion roadmap row), STATUS.md (session entry), CHANGELOG.md, phases/phase3_analysis_agents.md (eat_agent deleted), architecture/03_AGENT_SUBSYSTEM.md (Mode 2 updated, count_references source corrected), architecture/04_ORCHESTRATION_AND_PIPELINES.md (Phase 3 entry updated)

## 2026-03-15 (session 7 — Subagent Orchestration Refactor)
- `[2026-03-15]` Refactor — Created `utils/extractors.py`: consolidated computational functions from eat_agent (count_references, REFERENCE_PATTERNS), serp_agent (normalize_heading, extract_heading_keywords), entity_agent (ENTITY_VOCABULARY, extract_entities, extract_entities_from_clusters, compute_coverage_score), psychology_agent (compute_word_count, compute_sentence_count, compute_avg_sentence_length, compute_readability_label), funnel_agent (classify_funnel_stage, compute_funnel_score, all signal/pattern constants) | utils/extractors.py
- `[2026-03-15]` Feature — Created `utils/data_prep.py`: pre-computation pipeline that enriches structured_pages.json with per-page entity extraction, readability metrics, funnel classification, reference counts, and heading keyword pools. Runs before subagents via `python -m utils.data_prep` → writes `.seo-memory/analysis_prep.json` | utils/data_prep.py
- `[2026-03-15]` Feature — Created `/seo-audit` skill (`~/.claude/skills/seo-audit/SKILL.md`): orchestrates full SEO pipeline via 9 Claude Code subagents across 4 layers. Layer 2 runs 5 analysis subagents in parallel (E-E-A-T/Haiku, SERP/Haiku, Entity/Haiku, Psychology/Sonnet, Funnel/Haiku). Layer 2.5 runs Opportunity Detection (Sonnet). Layer 3 runs Synthesis (Opus) with cross-agent deduplication. Layer 3.5 runs Report Compiler (Sonnet) + QA Verifier (Haiku) in parallel | ~/.claude/skills/seo-audit/SKILL.md
- `[2026-03-15]` Refactor — Simplified 8 agent files to thin wrappers importing from `utils/extractors.py`: eat_agent.py, serp_agent.py, entity_agent.py, psychology_agent.py, funnel_agent.py (all use extractors), opportunity_detector.py, synthesis_agent.py, qa_agent.py (backwards-compat notes added). All 21 existing tests pass | agents/*.py
- `[2026-03-15]` Docs — KNOWN_ISSUES.md: moved 4 issues to Resolved (SynthesisAgent concat, QA infinite loop, E-E-A-T negation blindness, SynthesisAgent ignoring funnel data) | docs/KNOWN_ISSUES.md
- `[2026-03-15]` Docs — STATUS.md: added subagent orchestration refactor summary | docs/STATUS.md
- `[2026-03-15]` Docs — 03_AGENT_SUBSYSTEM.md: documented subagent architecture, extractors.py, data_prep.py, /seo-audit skill flow | docs/architecture/03_AGENT_SUBSYSTEM.md

## 2026-03-15 (session 4 — QA-1A + QA-2)
- `[2026-03-15]` QA-1A ✅ — Created `tests/test_crawler_accuracy.py` (251 tests, 248 pass, 3 skip). Covers output structure (all 35 fields), ground truth comparison (16 pages vs benchmark_truth.json), extract_page_data() determinism, Lighthouse graceful fallback, edge cases | tests/test_crawler_accuracy.py
- `[2026-03-15]` QA-2 Fix — `structuring/schema.py`: `infer_page_type()` replaced hardcoded `ecowellonline.com` split with `urlparse` — now correctly types Shopify competitor pages (`/products/` → `product`, `/blogs/` → `blog`). Previous behaviour: all competitor URLs → `unknown` | structuring/schema.py
- `[2026-03-15]` QA-2 Enhance — `structuring/schema.py`: added `competitor_domain`, `competitor_name`, `word_count`, `reading_ease`, `external_links` fields to `CanonicalPage` | structuring/schema.py
- `[2026-03-15]` QA-2 Enhance — `structuring/normalizer.py`: `_detect_seo_issues()` expanded with 6 new better-than-Screaming-Frog checks: `title_too_short`, `meta_description_too_long`, `meta_description_too_short`, `thin_content`, `missing_og_image`, `schema_missing_on_product` | structuring/normalizer.py
- `[2026-03-15]` QA-2 Enhance — `structuring/normalizer.py`: `normalize_page()` now passes `competitor_domain`, `competitor_name`, `word_count`, `reading_ease`, `external_links` into canonical schema; fixed `_extract_product_data()` to handle `image` as ImageObject dict or list | structuring/normalizer.py
- `[2026-03-15]` QA-2 Enhance — `structuring/normalizer.py`: `run_normalizer()` now reads both `audit_state.json` (Ecowell) and `competitor_cache.json`; writes `structured_pages.json` (all 16), `ecowell_structured.json` (7), and per-competitor files in `.seo-memory/competitors/{domain}.json` (6 files) | structuring/normalizer.py
- `[2026-03-15]` QA-2 Data — Re-ran normalizer: 16/16 pages normalized successfully. Per-competitor outputs: aceblend_com, cosmix_in, kapiva_in, organicindia_com, oziva_in, wellbeingnutrition_com | .seo-memory/structured_pages.json, .seo-memory/ecowell_structured.json, .seo-memory/competitors/*
- `[2026-03-15]` QA-2 ✅ — Created `tests/test_normalizer_correctness.py` (60 tests, 60 pass). Covers schema compliance, infer_page_type, FAQ extraction (both paths), product data, media dedup, SEO issue propagation + new checks, noise filtering, determinism, validator | tests/test_normalizer_correctness.py
- `[2026-03-15]` Docs — Updated `06_TESTING_ARCHITECTURE.md`: regenerated with current fixture map (incl. ecowell_structured.json, competitors/), fixed infer_page_type spec table, data regeneration rule | docs/architecture/06_TESTING_ARCHITECTURE.md

## 2026-03-15 (session 6)
- `[2026-03-15]` Docs — `06_TESTING_ARCHITECTURE.md`: added Pipeline Ownership Map (ASCII flow diagram) at the top showing which QA phase and test file owns each check at each pipeline node. Added "Where to Add a New Check" routing table. Prevents cross-phase test redundancy without requiring a new file | docs/architecture/06_TESTING_ARCHITECTURE.md
- `[2026-03-15]` Docs — `INDEX.md`: added mandatory "Before Writing Any Test → 06_TESTING_ARCHITECTURE.md" callout as the first visible warning after the title | docs/INDEX.md

## 2026-03-15 (session 5)
- `[2026-03-15]` Refactor — Restructured `config.yaml` competitors from flat list to `brand_competitors` + `product_competitors` (per product_slug). Organic India scoped to Diabevita only; Aceblend brand-level only (avoids crawling unrelated product pages) | config.yaml
- `[2026-03-15]` Refactor — `crawler/competitor_crawler.py`: new `crawl_competitors(config)` signature; tags each crawled page with `competitor_type` ("brand"/"product") and `product_slug` | crawler/competitor_crawler.py
- `[2026-03-15]` Refactor — `agents/base_agent.py`: added `_context_dir`, `_product_slug_for_url()`, `load_product_context_json()`, updated `load_competitor_pages()` with type/slug filters | agents/base_agent.py
- `[2026-03-15]` Refactor — `agents/serp_agent.py`: per-page competitor scoping using `_product_slug_for_url()`; removed duplicate helper (now in BaseAgent) | agents/serp_agent.py
- `[2026-03-15]` Refactor — `agents/entity_agent.py`: per-page vocabulary expansion from `{slug}_keyword_clusters.json` ingredient entities; scoped competitor pool | agents/entity_agent.py
- `[2026-03-15]` Refactor — `agents/competitor_discovery.py`: ignored domains now read from `brand_competitors` + `product_competitors` (not old `competitors:`) | agents/competitor_discovery.py
- `[2026-03-15]` Refactor — `generator/programmatic_generator.py`: seeds now loaded from product JSON (tier1/2 keywords + blog titles + FAQ leads) via `load_product_context_json()`; falls back to `keyword_bank.md` for non-product pages; fixed broken `context_dir` path | generator/programmatic_generator.py
- `[2026-03-15]` Refactor — `reporting/compiler.py`: `compile_competitor_landscape()` reads from both `brand_competitors` and `product_competitors` | reporting/compiler.py
- `[2026-03-15]` Context — Created 8 product-specific JSON files in `.seo-context/diabevita/`: keywords, keyword_clusters, priority_matrix, competitor_profiles, content_map, faq_prompts, compliance, ad_groups | .seo-context/diabevita/*
- `[2026-03-15]` Tests — Updated `test_phase9_generator.py`: new tests for product JSON seed extraction and fallback to keyword_bank.md | agents/tests/test_phase9_generator.py
- `[2026-03-15]` Tests — Fixed `test_phase3_integration.py`: removed assertion on deleted `competitor_pages_analysed` key | agents/tests/test_phase3_integration.py
- `[2026-03-15]` Tests — Fixed `test_phase8_discovery.py`: mock_config updated from `competitors:` to `brand_competitors:` | agents/tests/test_phase8_discovery.py
- `[2026-03-15]` Docs — Updated `03_AGENT_SUBSYSTEM.md`: new BaseAgent methods, scoped SERP/Entity/Generator agent descriptions | docs/architecture/03_AGENT_SUBSYSTEM.md
- `[2026-03-15]` Docs — Updated `04_ORCHESTRATION_AND_PIPELINES.md`: added Competitor Configuration section documenting brand/product split and product registry | docs/architecture/04_ORCHESTRATION_AND_PIPELINES.md
- `[2026-03-15]` Docs — Updated `phase8_competitor_detection.md`: documented new config structure and competitor_type/product_slug tagging | docs/phases/phase8_competitor_detection.md
- `[2026-03-15]` Docs — Updated `phase9_programmatic_seo.md`: corrected filename, documented product JSON seed resolution logic | docs/phases/phase9_programmatic_seo.md

## 2026-03-15
- `[2026-03-15]` QA-0 — End goal documented in INDEX.md: 3 deliverables (Brand Report, Diabevita Product Report, Diabevita Content Guide) with verifiable content standard | docs/INDEX.md
- `[2026-03-15]` QA-0 — Generated benchmark_truth.json (16 pages, crawl4ai+SF cross-validated) and benchmark_urls.txt | tests/fixtures/*
- `[2026-03-15]` QA-0 — Built compare_crawlers.py: crawl4ai vs Screaming Frog parity report, JS-render divergence detection, avg parity 0.72 | tests/comparison/compare_crawlers.py
- `[2026-03-15]` QA-0 — Ran Screaming Frog CLI (headless, free tier) on all 16 benchmark URLs; confirmed crawl4ai correct on JS-rendered pages (Kapiva, OZiva) | tests/comparison/sf_output/internal_all.csv
- `[2026-03-15]` QA-0 — site_crawler.py major upgrade: 15 SF-parity gaps closed (status codes, response headers, security analysis, external links, robots.txt check, readability/Flesch, canonical-is-different, URL analysis, H1/H2 deep analysis, image size attrs, opt-in image/ext-link HEAD checks) | crawler/site_crawler.py
- `[2026-03-15]` QA-0 — config.yaml restructured: added site.products registry, brand_competitors, product_competitors (per-product with product_slug), check_image_sizes/check_external_links flags | config.yaml
- `[2026-03-15]` QA-0 — README.md updated with standalone crawler usage, audit depth table (always-on vs opt-in checks) | README.md
- `[2026-03-15]` QA-0 — Re-crawled all 7 Ecowell pages with upgraded crawler; audit_state.json now has 35 fields per page including seo_issues list | .seo-memory/audit_state.json
- `[2026-03-15]` Docs — Created 06_TESTING_ARCHITECTURE.md: lean test index with fixture map, responsibility boundaries, and running instructions | docs/architecture/06_TESTING_ARCHITECTURE.md
- `[2026-03-15]` Docs — QA-2_normalizer.md: added cross-reference section listing which SEO checks are already owned by QA-1A to prevent redundant test logic | docs/plans/QA_14_03_2026/phases/QA-2_normalizer.md
- `[2026-03-15]` Docs — 05_TECH_STACK: demoted Screaming Frog to QA-only tool section (not production stack); marked for uninstall after QA-0 | docs/architecture/05_TECH_STACK_AND_CONVENTIONS.md

## 2026-03-14
- `[2026-03-14]` QA — Created QA verification harness plan: 15 phases, 4 layers (Data/Transform/Reasoning/Decision) | docs/plans/QA_14_03_2026/plan_qa.md
- `[2026-03-14]` QA — Created 11 detailed QA phase docs with file refs, task lists, success criteria | docs/plans/QA_14_03_2026/phases/*
- `[2026-03-14]` QA — Archived v2 phase docs into plans/plan_v2/ folder | docs/plans/plan_v2/*
- `[2026-03-14]` QA — Updated INDEX.md, STATUS.md, KNOWN_ISSUES.md for QA phase tracking | docs/*
- `[2026-03-14]` QA — Documented 12 known issues (2 critical, 3 high, 5 medium, 2 low) | docs/KNOWN_ISSUES.md

## 2026-03-13
- `[2026-03-13]` Ph9 St30-32 — Programmatic SEO Generator + LLM Client implemented. Generates content drafts based on topic seeds and templates | generator/programmatic_generator.py, utils/llm_client.py, .seo-context/*
- `[2026-03-13]` Ph8 St27-29 — Competitor Discovery + Change Detector + Snapshotting logic implemented | utils/serp_service.py, agents/competitor_discovery.py, agents/change_detector.py, crawler/competitor_crawler.py
- `[2026-03-13]` Ph7 St24-26 — QA Agent implemented, verifies evidence citations, and integrated with rerun loop | agents/qa_agent.py, orchestrator.py, agents/tests/test_phase7_qa.py
- `[2026-03-13]` Ph6 St21-23 — Report Compiler implemented, generates Markdown reports for products, opportunities, and competitors | reporting/compiler.py, orchestrator.py
- `[2026-03-13]` Ph5 St18-20 — Synthesis Agent implemented, enforces evidence-citation rule, and outputs synthesis.json | agents/synthesis_agent.py, orchestrator.py, agents/tests/test_phase5_synthesis.py
- `[2026-03-13]` Ph4 St15-17 — Opportunity Detector implemented, integrated into orchestrator, and verified with tests | agents/opportunity_detector.py, orchestrator.py, agents/tests/test_phase4_opportunity.py
- `[2026-03-13]` Ph3 St8-14 — Phase 3 specialist agents (E-E-A-T, SERP, Entity, Psychology, Funnel) implemented and integrated | agents/*
- `[2026-03-13]` Ph2 St7 — Schema validator passes all pages, SEO issues auto-flagged (title_too_long, missing_alt_text) | structuring/validator.py
- `[2026-03-13]` Ph2 St6 — Normalizer pipeline: FAQ extraction, media dedup, product data extraction | structuring/normalizer.py
- `[2026-03-13]` Ph2 St5 — Canonical page schema (product/blog/collection/page/homepage) with Pydantic | structuring/schema.py
- `[2026-03-13]` Ph1 St4 — Verified crawler on live Ecowell site and confirmed JSON outputs | .seo-memory/*
- `[2026-03-13]` Ph1 St1–3 — Implemented async site and competitor crawlers with Crawl4AI | seo-orchestrator/crawler/*
- `[2026-03-13]` Ph1 St1 — Enforced local dependency rule (package.json + rules) | .agent/rules.md, package.json
- `[2026-03-13]` Ph1 St1 — Setup project skeleton and CLI orchestrator | seo-orchestrator/*

## 2026-03-12
- `[2026-03-12]` Ph0 — Revised plan v1→v2: full SRS ingestion, 9 phases, 32 steps | docs/plans/plan_v2.md
- `[2026-03-12]` Ph0 — Created phase files for all 9 phases | docs/phases/*
- `[2026-03-12]` Ph0 — Updated INDEX, STATUS, RESEARCH, DEPENDENCY_MAP from SRS | docs/*
- `[2026-03-12]` Ph0 — Initialized centralized docs and workflows for multi-agent setup | docs/*, .agents/*
