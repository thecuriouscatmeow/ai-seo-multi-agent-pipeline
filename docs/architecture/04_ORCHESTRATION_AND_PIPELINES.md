# 04 Orchestration and Pipelines
> How the system manages the 14-phase lifecycle and handles concurrency.

## The Central Controller (`orchestrator.py`)
The `orchestrator.py` script acts as the brain of the system, managing the sequential and parallel execution of each phase.

### Execution Modes
1.  **Full Pipeline**: Runs all implemented phases in the defined order (see below).
2.  **Phase-Specific**: Run a single phase with `python orchestrator.py --phase X`.
3.  **Dry Run**: Use `--dry-run` to log intent without side effects.

### CLI Arguments
| Flag | Type | Default | Purpose |
|---|---|---|---|
| `--phase` | int (1-14) | None (full pipeline) | Run a specific phase only |
| `--dry-run` | flag | false | Print what would run without executing |
| `--query-budget` | int | None (uses config) | Override query budget for Phase 10 |
| `--strategy-option` | str | None (uses recommended) | Override strategy option for Phase 12 |

## The 14-Phase Lifecycle

| Phase | Category | Main Task | Script/Agent |
|---|---|---|---|
| **1** | Crawling | Extract raw data from site/competitors. | `site_crawler.py`, `competitor_crawler.py` |
| **2** | Structuring | Normalize raw JSON into Canonical Page Schema. | `normalizer.py`, `validator.py` |
| **3** | Analysis | Run 2 Python agents; E-E-A-T, SERP, Entity via `/seo-audit` subagents. | `psychology_agent.py`, `funnel_agent.py`; E-E-A-T + SERP + Entity → `/seo-audit` skill (data_prep.py + Haiku subagents) |
| **4** | Opportunity | Identify content gaps and query clusters. | `opportunity_detector.py` |
| **5** | Synthesis | Merge all agent outputs into a unified strategy. | `synthesis_agent.py` |
| **10** | Query Intelligence | Build query universe, classify intent, cluster topics. | `query_intelligence_agent.py` |
| **11** | Market Intelligence | Site scorecard, traffic value, growth stage. | `market_intelligence_agent.py` |
| **12** | Strategy | Impact/effort scoring, quadrant classification, options. | `strategy_engine.py` |
| **13** | Executive Reports | State, opportunity, and strategy reports. | `reporting/compiler_v2.py` |
| **14** | Playbook | Sprint-based execution plan with effort estimates. | `playbook_generator.py` |
| **6** | Reporting | Compile per-page Markdown reports. | `reporting/compiler.py` |
| **7** | QA | Validate all outputs for unsupported claims. | `agents/qa_agent.py` |
| **8** | Competitor | Discovery mining + diffing current vs cached. | `agents/competitor_discovery.py`, `agents/change_detector.py` |
| **9** | Programmatic | Identify clusters and generate content. | `generator/programmatic_generator.py` |

### Full Pipeline Ordering
The full pipeline runs in this explicit order (not by phase number):
```
1 → 2 → 3 → 4 → 5 → 10 → 11 → 12 → 13 → 14 → 6 → 7 → 8 → 9
```
Phases 10-14 run after synthesis (Phase 5) because they consume its output. The original output phases (6-9) run last. QA (Phase 7) now also validates Phase 10-14 outputs.

## Competitor Configuration (`config.yaml`)
Phase 1 reads a two-level competitor structure to separate brand-level from product-level crawling:

```yaml
brand_competitors:         # Sites whose brand values/audience align with Ecowell overall
  - name: "Wellbeing Nutrition"
    base_url: "https://wellbeingnutrition.com"
    target_urls: [...]

product_competitors:       # Per-product: specific pages from any brand
  - product_slug: "diabevita"
    competitors:
      - name: "Kapiva"
        base_url: "https://kapiva.in"
        target_urls:
          - "https://kapiva.in/blood-sugar-chronic-care/..."
```

Each crawled page is tagged with `competitor_type` (`"brand"` or `"product"`) and `product_slug` (the Ecowell product it competes with, or `null` for brand crawls). This metadata is stored in `competitor_cache.json` and used by analysis agents to scope their comparisons.

The `site.products[]` registry maps product slugs to their canonical Ecowell URLs:
```yaml
site:
  products:
    - slug: "diabevita"
      url: "https://www.ecowellonline.com/products/anti-diabetic-powder-diabevita-sugar-control"
```
Agents call `_product_slug_for_url(url)` at runtime to resolve any Ecowell URL to its product slug, then load only the relevant context files and competitor pool for that slug.

## Concurrency and Performance
*   **Asyncio**: The system heavily utilizes Python's `asyncio` for non-blocking I/O, particularly during the crawling phase.
*   **Sequential Agents**: While the agents *could* run in parallel, Phase 3 currently runs them sequentially for easier debugging and clear logging of their individual outputs.
*   **Memory-Driven**: Because the state is preserved in `.seo-memory/`, any phase can be re-run independently without re-starting the entire pipeline (assuming its dependencies are met).

## Error Handling
The orchestrator uses a "Fail-Fast" strategy for Phase 2 (Data Structuring). If the normalization fails to meet the schema requirements, the system terminates to prevent agents from analyzing invalid data.

---
*Next: [05_TECH_STACK_AND_CONVENTIONS.md](./05_TECH_STACK_AND_CONVENTIONS.md)*
