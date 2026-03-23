# 03 Agent Subsystem
> Modular, specialized agents that perform targeted SEO audits.

## Core Design Philosophy
The system follows a **Multi-Agent Orchestration** pattern where each agent has a narrow focus and limited context.

1.  **Evidence-Only**: Agents are prohibited from "inventing" data. They must operate on the evidence provided in `.seo-memory/`.
2.  **Narrow Context**: Each agent only sees the data relevant to its specific domain (e.g., the E-E-A-T agent doesn't care about page speed).
3.  **JSON In/JSON Out**: Agents communicate via the file system using standardized JSON schemas.

## Dual Execution Modes

The agent subsystem supports two execution paths:

### Mode 1: `/seo-audit` Skill (Recommended)
The `/seo-audit` Claude Code skill replaces the broken heuristic Python agents with LLM-powered subagents. This mode:
- Pre-computes mechanical metrics via `utils/data_prep.py`
- Dispatches Claude Code subagents (Haiku/Sonnet/Opus) for real semantic analysis
- Performs genuine cross-agent synthesis with deduplication (Opus)
- Runs strategy intelligence pipeline (Layers 4–7.5) with progressive LLM enrichment
- Resolves negation blindness, concat-only synthesis, and QA infinite loop issues

### Mode 2: Python CLI (Partial)
`eat_agent.py` and `entity_agent.py` have been deleted — E-E-A-T and Entity analysis run exclusively via the `/seo-audit` skill. Entity pre-computation (vocabulary building, regex matching, gap detection, frequency counting) runs via `utils/data_prep.py`; the Haiku subagent performs relevance filtering and re-ordering. The remaining 2 Python agents (Psychology, Funnel) still run via `python orchestrator.py --phase 3` for backwards compatibility. Phase 10-14 Python agents are NOT deletion candidates — they perform mechanical computation that subagents rely on.

## Shared Utilities

### `utils/extractors.py`
Consolidated pure functions extracted from Phase 3 agents. No I/O, no logging, no side effects.

| Function | Source Agent | Purpose |
|---|---|---|
| `count_references()` | data_prep | Count .gov/.edu/.org links and citation markers (used by data_prep.py; eat_agent.py deleted) |
| `normalize_heading()` | serp_agent | Lowercase + strip punctuation |
| `extract_heading_keywords()` | serp_agent | Extract meaningful words from headings |
| `extract_entities()` | data_prep | Find vocabulary entities in text (presence check) |
| `extract_entities_from_clusters()` | data_prep | Parse product keyword_clusters JSON — covers primary_actives, supporting_ingredients, primary_benefits, secondary_benefits, use_case_timing, audience_segments, trust_and_clean_label, comparative_keywords.safe_comparisons |
| `compute_coverage_score()` | data_prep | Map entity coverage ratio to 0-10 |
| `compute_word_count()` | psychology_agent | Count words in text |
| `compute_sentence_count()` | psychology_agent | Count sentences in text |
| `compute_avg_sentence_length()` | psychology_agent | Average words per sentence |
| `compute_readability_label()` | psychology_agent | easy/moderate/complex |
| `classify_funnel_stage()` | funnel_agent | Classify page as tofu/mofu/bofu |
| `compute_funnel_score()` | funnel_agent | Score funnel balance |

Also exports: `ENTITY_VOCABULARY`, `REFERENCE_PATTERNS`, all funnel signal/pattern constants, `PAGE_TYPE_STAGE`.

### `utils/scoring.py`
Pure functions for strategic scoring. Same no-I/O, no-logging pattern as `extractors.py`.

| Function | Purpose |
|---|---|
| `compute_traffic_value()` | Monthly traffic value estimate: volume * CTR * CPC * intent_weight |
| `get_intent_weight()` | Intent category → weight (informational=0.2, commercial=0.9, etc.) |
| `estimate_ctr_by_position()` | SERP position → CTR curve lookup (pos 1=31.7%, None=1%) |
| `compute_impact_score()` | Weighted 0-10 impact from demand, intent, gap, competition |
| `compute_effort_score()` | 1-5 effort from content type + dev_required + dependencies |
| `classify_quadrant()` | Impact/effort → quick_win / strategic_bet / fill_in / deprioritize |
| `compute_entity_dominance()` | Our entity count vs competitors ratio |
| `detect_growth_stage()` | Domain age + keywords + content → launch / early_growth / growth / mature |
| `compute_cluster_opportunity_score()` | Weighted cluster score from demand, intent, gap, size |

Default constants exported: `DEFAULT_INTENT_WEIGHTS`, `DEFAULT_CTR_CURVE`, `DEFAULT_IMPACT_WEIGHTS`, `DEFAULT_EFFORT_SCALE`, `DEFAULT_EFFORT_HOURS`.

### `utils/data_prep.py`
Pre-computation pipeline that runs BEFORE subagents. Enriches `structured_pages.json` with per-page metrics.

```
python -m utils.data_prep
  Input:  .seo-memory/structured_pages.json + competitor_cache.json + config.yaml
  Output: .seo-memory/analysis_prep.json
```

Per-page enrichment:
- Entity extraction (entities_found, entity_gaps, coverage_score, competitor_entity_pool, top_by_frequency)
- Readability metrics (word_count, avg_sentence_length, readability_label)
- Funnel stage classification + score
- Reference count
- Heading keywords + competitor heading keyword pools

## The `BaseAgent` Framework
All agents inherit from `BaseAgent`, which provides shared utilities:

*   **`load_structured_pages()`**: Ingests normalized page data.
*   **`load_competitor_pages(competitor_type=None, product_slug=None)`**: Ingests cached competitor data from `competitor_cache.json`. Accepts optional filters so agents only receive the competitor pool relevant to the current page (brand-level or product-level by slug).
*   **`save_output()`**: Standardizes the writing of JSON results to `.seo-memory/`.
*   **`_llm_analyze()`**: A hook for LLM calls (Gemini/Claude). *Note: Currently a heuristic-based stub in Phase 3.*
*   **`_product_slug_for_url(url)`**: Matches a URL against the `site.products[]` registry in `config.yaml` and returns the product slug (e.g. `"diabevita"`), or `None` if the URL is not a product page.
*   **`load_product_context_json(product_slug, filename)`**: Loads a file from `.seo-context/{product_slug}/{filename}` as JSON. Used by agents to load only the context relevant to the specific product they are currently analyzing. Returns `{}` with a warning if the file does not exist.
*   **`_context_dir`**: Instance variable pointing to the `.seo-context/` root. Mirrors the `_memory_dir` pattern.

## Analysis Agents (Phase 3)

### 3.1 E-E-A-T Agent (`eat_agent.py`)
*   **Focus**: Expertise, Experience, Authoritativeness, Trustworthiness.
*   **Python mode**: Scans for scientific terminology, citations, author bios, and trust signals using keyword matching. Known limitation: negation blindness.
*   **Subagent mode** (Haiku): Reads actual content semantically. Evaluates whether expertise signals are genuine vs marketing. Negation-aware.
*   **Output**: `eat_analysis.json` (Scores 0-10 + specific gaps).

### 3.2 SERP Agent (`serp_agent.py`)
*   **Focus**: Competitive content coverage.
*   **Python mode**: For each Ecowell page, calls `_product_slug_for_url()` to determine scope. Compares heading keywords against scoped competitor pool.
*   **Subagent mode** (Haiku): Compares semantically — "Protein Absorption Rate" and "How Your Body Digests Protein" recognized as covering the same topic.
*   **Output**: `serp_analysis.json` (Missing sections/topics).

### 3.3 Entity Agent (deleted — `data_prep.py` + Haiku subagent)
*   **Focus**: Semantic SEO and knowledge graph coverage.
*   **Python path deleted**: `entity_agent.py` removed. All mechanical computation moved to `utils/data_prep.py` (vocabulary building, regex entity matching, competitor pool, gap detection, frequency counting → `top_by_frequency`).
*   **Subagent mode** (Haiku): Reads pre-computed data from `analysis_prep.json`. Performs qualitative evaluation only — filters irrelevant gaps, re-orders by topic relevance, focuses on AI search entity graph authority.
*   **Output**: `entity_gaps.json` (written by Haiku subagent, same schema).

### 3.4 Customer Psychology Agent (`psychology_agent.py`)
*   **Focus**: Conversion rate optimization and trust-building.
*   **Python mode**: Counts benefit/feature/problem/CTA phrases.
*   **Subagent mode** (Sonnet): Reads actual copy and evaluates quality holistically — benefit framing, empathy, CTA positioning, narrative persuasiveness.
*   **Output**: `psychology_analysis.json`.

### 3.5 Funnel Agent (`funnel_agent.py`)
*   **Focus**: User journey mapping.
*   **Python mode**: Categorizes pages as TOFU/MOFU/BOFU via URL patterns, page_type, and signal scoring. Classification logic is sound.
*   **Subagent mode** (Haiku): Validates pre-computed classifications and adds strategic recommendations for funnel balance.
*   **Output**: `funnel_analysis.json`.

## Opportunity Detection (Phase 4)
The **OpportunityDetector** synthesizes gap data from entity and SERP agents into strategic opportunities.
*   **Subagent mode** (Sonnet): Evaluates opportunities strategically — is this worth pursuing for Ecowell's positioning? What content type should address it?

## Synthesis Agent (Phase 5)
The **Master Orchestrator Agent** that merges all Phase 3 and 4 outputs.
*   **Python mode**: Concatenation loop — no deduplication, no cross-agent reasoning. Known limitation.
*   **Subagent mode** (Opus): Performs real cross-agent deduplication, cross-referencing, and priority ranking. Same URL flagged by 3 agents → ONE consolidated action with multi-source evidence.

## Reporting & QA (Phase 6–7)

### 3.6 Report Compiler
*   **Subagent mode** (Sonnet): Generates executive-ready reports with Problem → Evidence → Action → Priority format.
*   **Output**: `reports/opportunity_reports/brand_report.md`, `reports/product_reports/diabevita_report.md`, `reports/product_reports/diabevita_content_guide.md`.

### 3.7 QA Agent (`agents/qa_agent.py`)
*   **Python mode**: String-matching for agent names in evidence citations. Known limitation: QA infinite loop.
*   **Subagent mode** (Haiku): Semantic cross-referencing — actually verifies data values match between synthesis claims and source JSONs. No auto-rerun on failure.
*   **Output**: `qa_audit.json` (Pass/Fail status).

## `/seo-audit` Skill Pipeline

```
/seo-audit <target>
  │
  ├─ 1. Read config.yaml, determine scope
  ├─ 2. LAYER 1 — Data Collection (sequential Bash)
  │     ├─ site_crawler → audit_state.json
  │     ├─ competitor_crawler → competitor_cache.json
  │     └─ normalizer → structured_pages.json
  ├─ 3. LAYER 1.5 — Pre-compute Metrics (Bash)
  │     └─ data_prep → analysis_prep.json
  ├─ 4. LAYER 2 — Analysis (5 parallel subagents)
  │     ├─ E-E-A-T (Haiku)     → eat_analysis.json
  │     ├─ SERP (Haiku)         → serp_analysis.json
  │     ├─ Entity (Haiku)       → entity_gaps.json
  │     ├─ Psychology (Sonnet)  → psychology_analysis.json
  │     └─ Funnel (Haiku)       → funnel_analysis.json
  ├─ 5. LAYER 2.5 — Opportunity Detection (Sonnet)
  │     └─ content_opportunities.json
  ├─ 6. LAYER 3 — Synthesis (Opus)
  │     └─ synthesis.json
  ├─ 7. LAYER 3.5 — Output (2 parallel subagents)
  │     ├─ Report Compiler (Sonnet) → reports/*.md
  │     └─ QA Verifier (Haiku) → qa_audit.json
  ├─ 8. LAYER 4 — Query Intelligence
  │     ├─ Python: QueryIntelligenceAgent → query_map.json
  │     └─ Haiku: cluster naming + territory relevance enrichment
  ├─ 9. LAYER 5 — Market Intelligence
  │     ├─ Python: MarketIntelligenceAgent → market_intelligence.json
  │     └─ Sonnet: positioning narrative enrichment
  ├─ 10. LAYER 6 — Strategy Engine
  │      ├─ Python: StrategyEngine → strategy.json
  │      └─ Opus: strategic framing + risk assessment enrichment
  ├─ 11. LAYER 7 — Executive Reports
  │      ├─ Python: ExecutiveReportCompiler → reports/executive/*.md
  │      └─ Opus: Minto Pyramid narrative rewrite
  └─ 12. LAYER 7.5 — Execution Playbook
         ├─ Python: PlaybookGenerator → execution_playbook.json
         └─ Sonnet: task description + dependency enrichment
```

**Layer dependencies:** Each layer waits for the previous to complete. Layers 4-7.5 are strictly sequential — each reads the previous layer's output.

## Strategy Intelligence (Phase 10–14)

These agents perform mechanical Python computation first, then the `/seo-audit` skill enriches their output with Claude subagents. Unlike Phase 3 agents, these are NOT deletion candidates — their Python logic is the primary computation layer.

### 3.10 Query Intelligence Agent (`agents/query_intelligence_agent.py`)
*   **Focus**: Building the query universe from seed keywords.
*   **Process**: Collects seeds from `{slug}_keywords.json` (iterates `tier1`, `tier2`, `tier3_summary.examples`, `long_tail_clusters.*.examples`), `{slug}_keyword_clusters.json` (recursively walked via `_extract_cluster_keywords()`), and `content_opportunities.json`. Classifies intent (informational/commercial/navigational). Estimates demand from `vol_india` / `vol` in known_volumes dict, or SERP presence proxy. Clusters queries by shared word overlap.
*   **PAA enrichment**: `_fetch_paa_data()` calls `SERPService.batch_search()` for top N queries (capped by `query_intelligence.query_budget`, default 50). Results are fed to `build_question_graph()` to populate `question_graph`. Requires `SERPER_API_KEY` — absent key yields empty graph (no crash).
*   **Keyword volume data**: Currently sourced from static `.seo-context/{slug}/{slug}_keywords.json` files. Future replacement: SemRush/DataForSEO API. See `seo-orchestrator/docs/KNOWN_ISSUES.md` KI-001.
*   **Subagent enrichment** (Haiku): Strategic cluster naming, territory relevance assessment.
*   **Output**: `query_map.json` (clusters, question_graph, uncovered_territories). `question_graph` entries: `{"parent": str, "children": [str, ...]}`.

### 3.11 Market Intelligence Agent (`agents/market_intelligence_agent.py`)
*   **Focus**: Aggregate site health and competitive positioning.
*   **Process**: Builds site scorecard from E-E-A-T, SERP, funnel data. Computes traffic value per cluster via `scoring.compute_traffic_value()` using real `vol_india` volumes from `{slug}_keywords.json`. Detects growth stage via `scoring.detect_growth_stage()`. Computes entity dominance per product from `entity_gaps.json` (our entity count + competitor entity pool) and competitor keyword count from `{slug}_competitor_profiles.json`.
*   **Inputs**: `query_map.json`, `synthesis.json`, `eat_analysis.json`, `serp_analysis.json`, `funnel_analysis.json`, `entity_gaps.json`, `structured_pages.json`.
*   **Subagent enrichment** (Sonnet): Positioning narrative, growth stage implications.
*   **Output**: `market_intelligence.json` (growth_stage, scorecard, traffic_value_analysis, competitive_positioning with `our_entity_count`, `competitor_entity_count`, `competitor_keyword_count`).

### 3.12 Strategy Engine (`agents/strategy_engine.py`)
*   **Focus**: Impact/effort scoring and strategic option generation.
*   **Process**: Scores each synthesis action for impact (demand + intent + gap + competition) and effort (content type + dev + dependencies). Classifies into quadrants. Generates 2-3 stage-aware strategic options. Recommends based on growth stage.
*   **Subagent enrichment** (Opus): Strategic framing, risk assessment, option narratives.
*   **Output**: `strategy.json` (impact_effort_matrix, strategic_options, recommended_option).

### 3.13 Executive Report Compiler (`reporting/compiler_v2.py`)
*   **Focus**: Executive-level strategic reports.
*   **Process**: Generates 3 Markdown reports: state of the union (scorecard, funnel, positioning), opportunity (query universe, cluster gaps), strategy (recommendation, roadmap, alternatives).
*   **Subagent enrichment** (Opus): Minto Pyramid rewrite for executive audience.
*   **Output**: `reports/executive/{state_report.md, opportunity_report.md, strategy_report.md}`.

### 3.14 Playbook Generator (`agents/playbook_generator.py`)
*   **Focus**: Sprint-based execution plan.
*   **Process**: Orders actions by quadrant priority + effort. Assigns to 3 sprints (Sprint 1: technical + trust, Sprint 2: page optimization, Sprint 3: content expansion). Classifies owner_type (content/dev/design/expert). Estimates effort hours per content type.
*   **Subagent enrichment** (Sonnet): Detailed deliverables, success criteria, dependency enrichment.
*   **Output**: `execution_playbook.json` (sprints, resource_summary).

## Discovery & Generation (Phase 8–9)

### 3.8 Competitor Discovery Agent (`agents/competitor_discovery.py`)
*   **Focus**: Identifying new high-threat domains and classifying their type.
*   **Logic**: Uses Serper.dev to mine SERPs for identified keyword gaps. Calculates a **Threat Score** based on reciprocal rank. After ranking, calls `classify_domain()` on each discovered domain to assign `domain_type: "healthcare" | "ecommerce" | "brand"`. Healthcare and editorial domains are no longer silently discarded — they are discovered, classified, and passed to the crawler for content modeling.
*   **Noise filter**: Only truly noisy domains are excluded (amazon, reddit, wikipedia, youtube, social platforms). Healthcare domains (healthline, webmd, mayoclinic, etc.) are now in-scope.
*   **Domain classifier** (`utils/domain_classifier.py`): Pure-function module. Checks against known-domain allowlists first; falls back to signal counting (HEALTHCARE_SIGNALS, ECOMMERCE_SIGNALS — ≥2 signals required). Note: `"editorial"` classification requires post-crawl analysis — see `seo-orchestrator/docs/KNOWN_ISSUES.md` KI-002.
*   **Output**: `discovered_competitors.json` — entries include `domain_type` field.

### 3.9 Programmatic Generator (`generator/programmatic_generator.py`)
*   **Focus**: Scalable content drafting.
*   **Logic**: Loads product-specific seeds from `.seo-context/{slug}/` JSON files. Falls back to `keyword_bank.md` for non-product pages.
*   **Output**: `programmatic_content.json` and `content_generation_report.md`.

## The LLM Infrastructure (`utils/llm_client.py`)
A shared utility that provides a consistent interface for **Gemini** and **Claude**.
*   **`generate_json()`**: Enforces JSON output from the LLM for structured analysis.
*   **`generate_text()`**: Returns raw text for flexible drafting.
*   **Deterministic Fallback**: Includes heuristic logic to provide valid placeholders even if API keys are missing.

---
*Next: [04_ORCHESTRATION_AND_PIPELINES.md](./04_ORCHESTRATION_AND_PIPELINES.md)*
