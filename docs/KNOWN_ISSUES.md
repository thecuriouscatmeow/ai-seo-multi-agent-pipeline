# Known Issues
> Ongoing problems, workarounds, and caveats. Maintained by agents.

## Active Issues

### Critical
- **QA Agent infinite loop (Phase 7):** `orchestrator.py:186-200` reruns Phase 5 if QA fails, but Phase 5 is deterministic (same inputs = same outputs). The rerun produces the same result, creating a no-op loop. **Fix planned in QA-7.**
- **SynthesisAgent is concat, not synthesis:** Merges findings by looping through each agent's output and creating separate actions. No cross-agent reasoning, no deduplication, no combined priority. URL flagged by 3 agents gets 3+ separate actions. **Fix planned in QA-5.**

### High
- **Existing tests are smoke tests:** All existing test files (test_phase3_integration.py through test_phase9_generator.py) check "did it run" not "is it correct". Example: `assert len(all_missing) >= 0` on line 194 of test_phase3_integration.py can never fail. **Fix: QA-3A through QA-3E add adversarial correctness tests.**
- **E-E-A-T agent negation blindness:** "No research supports this" counts "research" as a positive expertise signal. All agents use substring matching without negation detection. **Documented in QA-3A.**
- **`infer_page_type()` hardcodes ecowellonline.com:** Competitor URLs (kapiva.in, wellbeingnutrition.com, aceblend.com) all return `page_type: "unknown"`. Affects funnel classification and page-type-dependent logic. **File: `structuring/schema.py:72`**

### Medium
- **No live keyword volume API (SemRush/DataForSEO):** `QueryIntelligenceAgent` and `MarketIntelligenceAgent` build `known_volumes` from static `.seo-context/{slug}/{slug}_keywords.json` files. These are manually curated. Queries not in these files fall back to SERP-presence heuristics for demand estimation. Future fix: replace with SemRush/DataForSEO API at `_collect_seeds()` stage. See `seo-orchestrator/docs/KNOWN_ISSUES.md` KI-001 for full replacement spec.
- **`domain_classifier.py` never emits `"editorial"`:** `classify_domain()` returns `"healthcare"`, `"ecommerce"`, or `"brand"` — never `"editorial"`. Pure editorial domains (health blogs, wellness publications) are classified as `"brand"` and skipped by the editorial crawl in `competitor_crawler.py`. Post-crawl structural detection needed. See `seo-orchestrator/docs/KNOWN_ISSUES.md` KI-002.
- **Redundant `google-generativeai` dependency:** `utils/llm_client.py` imports `google.generativeai` at module level, causing `ModuleNotFoundError` in `generator/programmatic_generator.py` and `test_phase9_generator.py`. All LLM reasoning now uses Claude subagents — the Gemini code path is dead. **Fix:** Remove `google-generativeai` from `requirements.txt` and refactor `utils/llm_client.py` to drop the import.
- **Missing Gemini/Claude Keys (Phase 9):** `GEMINI_API_KEY` is required for the Programmatic SEO Generator to draft real content. Currently generates heuristic fallback placeholders when keys are missing.
- **Lighthouse Runtime Error:** During live site verification, Lighthouse failed on slow redirects. Handled by fallback to skip metrics.
- **LLM Client only implements Gemini:** Claude path in `utils/llm_client.py:63` returns `{"error": "Provider not yet fully implemented"}`.
- **No schema versioning:** `.seo-memory/` JSON files have no version field. Schema changes will silently break cached data.
- **Python 3.14+ requirement is premature:** `docs/architecture/05_TECH_STACK_AND_CONVENTIONS.md` specifies Python 3.14+ but codebase uses no 3.14-specific features. Should be 3.11+.
- **Change detector heading comparison may crash:** `change_detector.py:88-89` converts headings to `set()`, but if headings are dicts (not strings), this fails because dicts are unhashable.
- **SynthesisAgent ignores funnel_analysis.json:** Phase 3 produces funnel analysis but the synthesis agent doesn't read or use it.

### Low
- **No robots.txt enforcement at application level:** Config has `respect_robots_txt: true` but enforcement relies entirely on Crawl4AI internal behavior. No app-level check.
- **Paragraph word count omits headings/bullets:** `site_crawler.py:234` counts words from paragraphs only.

## Resolved Issues (session 9)
- **`QueryIntelligenceAgent` silent seed failure:** ~~`_collect_seeds()` called `kw_data.get("keywords", [])` — key does not exist in `{slug}_keywords.json` (tier1/tier2 structure). Zero seeds extracted. Known_volumes also broken (`"volume"` key). Demand scoring always returned "low".~~ **Resolved 2026-03-17:** Seed collection now iterates tier1/tier2/tier3_summary/long_tail_clusters. Added `_extract_cluster_keywords()` recursive walker for nested clusters. Volumes read from `vol_india`/`vol`. 64 tests pass.
- **`MarketIntelligenceAgent` entity dominance always 0:** ~~`_compute_competitive_positioning()` read `comp_profiles.get("our_entity_count", 0)` and `comp_profiles.get("competitor_entity_count", 0)` — neither key exists in `{slug}_competitor_profiles.json`. Both always 0. entity_dominance always 0.0. known_volumes also had same key bug as QI agent.~~ **Resolved 2026-03-17:** Entity counts now derived from `entity_gaps.json`. Competitor keyword count derived from `top_ranking_keywords` across all competitors. Known_volumes fixed.
- **`extract_entities_from_clusters()` incomplete coverage:** ~~Only walked `primary_actives`, `supporting_ingredients`, `primary_benefits`, `trust_and_clean_label`. Silently skipped `secondary_benefits`, `use_case_timing`, `audience_segments`, `comparative_keywords.safe_comparisons`.~~ **Resolved 2026-03-17:** All sections now covered.
- **`ProgrammaticGenerator` ingredient page seeds missing:** ~~`_extract_seeds_from_product_json()` only read `blog_posts.posts[].title`. `ingredient_pages.pages[].target_keywords` never seeded.~~ **Resolved 2026-03-17:** Ingredient page keywords now included.

## Resolved Issues
- **Missing SERP Credentials (Phase 8):** ~~Google Custom Search API required two keys (`GOOGLE_SEARCH_API_KEY` + `GOOGLE_SEARCH_CX`), both invalid/dormant.~~ **Resolved:** Switched to Serper.dev. `SERPER_API_KEY` in `.env`. 23/23 tests pass including live integration test.
- **SynthesisAgent is concat, not synthesis:** ~~Merges findings by looping through each agent's output and creating separate actions. No cross-agent reasoning, no deduplication, no combined priority.~~ **Resolved:** `/seo-audit` skill dispatches an Opus subagent that performs real cross-agent deduplication, cross-referencing, and priority ranking. Python wrapper retained for backwards compatibility.
- **QA Agent infinite loop (Phase 7):** ~~orchestrator.py reruns Phase 5 if QA fails, but Phase 5 is deterministic.~~ **Resolved:** `/seo-audit` skill does NOT auto-rerun on QA failure — reports issues to user instead. The QA subagent performs semantic cross-referencing instead of string matching.
- **E-E-A-T agent negation blindness:** ~~"No research supports this" counts "research" as a positive expertise signal.~~ **Resolved:** `/seo-audit` E-E-A-T subagent reads actual content semantically and evaluates whether signals are genuine vs marketing. Python heuristic wrapper retained for backwards compatibility.
- **SynthesisAgent ignores funnel_analysis.json:** ~~Phase 3 produces funnel analysis but the synthesis agent doesn't read or use it.~~ **Resolved:** `/seo-audit` synthesis subagent reads ALL 6 analysis JSONs including funnel_analysis.json.

Last updated: 2026-03-17 (session 10)
