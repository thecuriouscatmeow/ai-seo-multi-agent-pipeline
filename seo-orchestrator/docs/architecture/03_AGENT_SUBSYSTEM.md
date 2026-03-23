# Agent Subsystem — Architecture

## Overview

The SEO pipeline is composed of discrete agents, each responsible for a specific phase of analysis. Agents read from and write to `.seo-memory/` as their shared state store.

---

## QueryIntelligenceAgent

**Phase:** 10
**Output:** `.seo-memory/query_map.json`

Builds the query universe map: discovers queries from product keyword files and content opportunities, classifies intent, estimates demand, and clusters queries by topic similarity.

### Keyword Volume Data — Current State

Keyword volume data (`vol_india`, `vol`) is sourced from pre-researched context files:

```
.seo-context/{slug}/{slug}_keywords.json
```

These are manually populated JSON files containing tier1/tier2/long-tail keyword data with volume estimates. They act as a substitute for a real keyword API and are the primary data source for the `known_volumes` dict used by both `QueryIntelligenceAgent` and `MarketIntelligenceAgent`.

### SemRush / Keyword API — Future Replacement

**Current state:** Static JSON files in `.seo-context/{slug}/` are the only volume source.

**Future replacement:** SemRush API (or Ahrefs/DataForSEO) should replace these pre-researched files at the `_collect_seeds()` and `known_volumes` stage.

When implemented:
- `known_volumes` dict would be built from a SemRush keyword API call instead of reading tier1/tier2 from static JSON
- The `.seo-context/{slug}/` files become optional enrichment rather than the primary data source
- Affected agents: `QueryIntelligenceAgent`, `MarketIntelligenceAgent` (both read `known_volumes`)
- Entry point for the change: `QueryIntelligenceAgent._collect_seeds()` — replace static file reads with API call

### PAA Enrichment

`query_map.json.question_graph` is populated via `SERPService.search_enriched()` for the top 50 queries. Requires `SERPER_API_KEY` environment variable. When the key is absent, `question_graph` is returned as an empty list (no crash).

---

## CompetitorDiscoveryAgent

**Phase:** 8
**Output:** `.seo-memory/discovered_competitors.json`

Mines SERPs for the top opportunity keywords and scores discovered domains by reciprocal rank. Each discovered domain is classified by `utils.domain_classifier` as `brand`, `ecommerce`, or `healthcare`.

Editorial domains (those that rank for target keywords but aren't direct product competitors) are classified as `healthcare` or `brand` and passed to the crawler for content modeling.

---

## CompetitorCrawler

**Output:** `.seo-memory/competitor_cache.json`

Crawls brand and product competitor URLs defined in `config.yaml`, plus editorial/healthcare domains discovered via SERP (from `discovered_competitors.json`). Editorial pages are tagged `competitor_type: "editorial"` and appended to the cache without overwriting existing entries.
