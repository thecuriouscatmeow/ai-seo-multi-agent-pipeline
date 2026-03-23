# 02 Data Flow and Memory
> How information moves through the system and the structure of its shared memory.

## Shared Memory Architecture
The system uses a **file-based JSON memory** approach instead of a database to maintain transparency, ease of debugging, and token efficiency.

### 1. `.seo-memory/` (Short-term Memory)
Stores the state of the current audit and analysis outputs.

| File | Source | Description |
|---|---|---|
| `audit_state.json` | Site Crawler | Full technical SEO audit per page. 35 fields including: `status_code`, `seo_issues[]`, `external_links[]`, `response_headers_sample`, `flesch_reading_ease`, `readability`, `canonical_is_different`, `blocked_by_robots`, `protocol_relative_resources`, `is_https`, `url_length`, image analysis (alt, size attrs), heading analysis (duplicates, non-sequential). |
| `tech_metrics.json` | Site Crawler | Lighthouse/performance data (LCP, CLS, TBT, performance_score, seo_score). |
| `site_structure.json` | Site Crawler | Sitemap-style map of URLs and their internal link graph. |
| `structured_pages.json` | Normalizer | **The Core Schema.** Cleaned, normalized content for all pages. |
| `competitor_cache.json` | Comp. Crawler | Cached content from competitor sites for comparison. Same 35-field schema as audit_state. |
| `eat_analysis.json` | E-E-A-T Agent | Expertise, Authoritativeness, and Trust signals. |
| `serp_analysis.json` | SERP Agent | Competitive content gap analysis. |
| `entity_gaps.json` | Entity Agent | Semantic entity coverage vs. competitors. |
| `psychology_analysis.json` | Psych Agent | Conversion and trust triggers. |
| `funnel_analysis.json` | Funnel Agent | Content-to-conversion alignment (TOFU/MOFU/BOFU). |
| `synthesis.json` | Synthesis Agent | Merged findings with evidence-backed recommendations. |
| `query_map.json` | Query Intelligence Agent | Query universe: seeds, clusters, intent, demand, question graph. |
| `market_intelligence.json` | Market Intelligence Agent | Site scorecard, growth stage, traffic value, competitive positioning. |
| `strategy.json` | Strategy Engine | Impact/effort matrix, strategic options, recommended option. |
| `execution_playbook.json` | Playbook Generator | Sprint-based tasks with effort hours, owner types, dependencies. |
| `executive_reports_manifest.json` | Executive Report Compiler | Paths to the 3 generated executive reports. |

### Executive Reports (`reports/executive/`)
| File | Source | Description |
|---|---|---|
| `state_report.md` | Executive Report Compiler | Executive summary: scorecard, funnel balance, competitive positioning, product deep dives. |
| `opportunity_report.md` | Executive Report Compiler | Query universe overview, cluster opportunities by gap value, uncovered territories. |
| `strategy_report.md` | Executive Report Compiler | Recommended strategy, impact/effort quadrant summary, 90-day roadmap, alternatives. |

### QA Test Fixtures (`.seo-orchestrator/tests/`)
| File | Source | Description |
|---|---|---|
| `fixtures/benchmark_truth.json` | QA-0 (manual + SF) | Ground truth: 16 pages annotated with expected title, meta, H1/H2, schema, issues. Cross-validated crawl4ai vs Screaming Frog. |
| `fixtures/benchmark_urls.txt` | QA-0 | Flat list of 16 benchmark URLs for SF CLI and re-crawl. |
| `comparison/sf_output/internal_all.csv` | Screaming Frog CLI | Raw SF export for parity comparison. |
| `comparison/compare_crawlers.py` | QA-0 | Automated crawl4ai vs SF comparison script. Outputs parity report + refreshes benchmark_truth.json. |

### 2. `.seo-context/` (Long-term Memory / Strategy)
Stores static or semi-static strategic configuration. Global files live at the root; product-specific files live in a per-product subfolder.

**Global files (all products):**

| File | Purpose |
|---|---|
| `brand_strategy.md` | Brand voice, USP, compliance rules, and target audience. |
| `keyword_bank.md` | Generic keyword list — **fallback only** for products without a dedicated subfolder. |
| `content_templates.md` | Schemas for programmatic content generation. |

**Product-specific subfolders (`.seo-context/{product_slug}/`):**

Each product gets its own subfolder containing 8 focused JSON files. Agents load only the file(s) relevant to their domain — no agent receives the full set.

| File | Consuming Agents | Content |
|---|---|---|
| `{slug}_keywords.json` | SERP, Opportunity, Funnel | Tier 1–3 keywords with volume, CPC, trend, intent, and channel mapping |
| `{slug}_keyword_clusters.json` | Entity Agent | Ingredient entities, benefit messaging, use-case timing, audience segments — structured for semantic gap analysis |
| `{slug}_priority_matrix.json` | Synthesis, Opportunity | Top 25 keywords ranked by weighted priority score + budget allocation |
| `{slug}_competitor_profiles.json` | SERP, Competitor Discovery | 5 competitors: ranking keywords, observed tactics, weaknesses, Diabevita differentiation strategy |
| `{slug}_content_map.json` | Funnel, Programmatic Generator | Full page/blog/FAQ structure with H1/H2 map, TOFU/MOFU/BOFU classification, Schema.org JSON-LD |
| `{slug}_faq_prompts.json` | Psychology, E-E-A-T, Programmatic | 20 AI-search prompts (ChatGPT/Gemini/Perplexity) with optimal answers + 15-item FAQPage schema |
| `{slug}_compliance.json` | E-E-A-T, Psychology, ALL content | Danger zone keywords, safe phrasing table, mandatory disclaimers, E-E-A-T trust signals |
| `{slug}_ad_groups.json` | Programmatic Generator | 3 campaigns, 8 ad groups with keyword sets, bid strategies, and negative keyword master list |

**Current products with context subfolders:** `diabevita`

## Data Lifecycle

### Phase 1: Raw Extraction
`Crawl4AI` pulls raw HTML and metadata into `audit_state.json`.

### Phase 2: Normalization (The "Bottleneck")
The `normalizer.py` script transforms messy HTML into a **Canonical Page Schema**. All subsequent agents read ONLY from this schema.

**Canonical Schema Example:**
```json
{
  "url": "https://example.com/product",
  "page_type": "product",
  "title": "...",
  "headings": ["H1: ...", "H2: ..."],
  "sections": [
    {"heading": "Benefits", "content": "..."}
  ],
  "schema_types": ["Product", "Review"]
}
```

### Phase 3-5: Analysis & Synthesis
Agents ingest `structured_pages.json` and optionally `competitor_cache.json`, performing specialized audits and writing their specific `*_analysis.json` files. The Synthesis agent then reads all analysis files to create the final strategic plan.

### Phase 10-14: Strategy Intelligence
The strategy intelligence pipeline reads synthesis + analysis outputs and produces increasingly strategic artifacts:

```
query_map.json → market_intelligence.json → strategy.json → execution_playbook.json
                                                          → reports/executive/*.md
```

Each phase consumes the output of the previous phase plus relevant analysis files. This chain transforms raw findings into prioritised, sprint-ready action plans.

---
*Next: [03_AGENT_SUBSYSTEM.md](./03_AGENT_SUBSYSTEM.md)*
