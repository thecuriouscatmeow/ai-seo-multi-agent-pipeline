# Known Issues & Future Work

## Priority: Medium

---

### [KI-001] Keyword Volume Data — No Live API Integration

**Status:** By design (temporary)
**Affects:** `QueryIntelligenceAgent`, `MarketIntelligenceAgent`

**Current state:**
Keyword volume data (`vol_india`, `vol`) comes from pre-researched static JSON files located at:

```
.seo-context/{slug}/{slug}_keywords.json
```

These files are manually populated and act as a substitute for a real keyword data API. The `known_volumes` dict in both agents is built by reading tier1/tier2/long-tail entries from these files.

**Impact:**
- Volume data does not refresh automatically
- New keywords discovered via SERP or competitor analysis have no volume data unless manually added
- Demand estimation falls back to SERP presence heuristics for any query not in the static files

**Future replacement:**
Integrate SemRush API (or Ahrefs/DataForSEO) at the `_collect_seeds()` stage:

1. Replace static JSON reads in `QueryIntelligenceAgent._collect_seeds()` with a SemRush keyword API call
2. Build `known_volumes` from API response rather than from `.seo-context/` files
3. The `.seo-context/{slug}/` files become optional enrichment (useful for curated overrides) rather than the primary data source

**Files to change when implementing:**
- `agents/query_intelligence_agent.py` — `_collect_seeds()` method, `known_volumes` construction
- `agents/market_intelligence_agent.py` — wherever it reads `known_volumes` from context files
- Add a `semrush_api_key` config entry in `config.yaml`

---

### [KI-002] Editorial Domain Classification — No "editorial" Type Emitted Yet

**Status:** By design (pending crawl data)
**Affects:** `CompetitorDiscoveryAgent`, `CompetitorCrawler`

**Current state:**
`utils.domain_classifier.classify_domain()` returns `"brand"`, `"ecommerce"`, or `"healthcare"` — not `"editorial"`. The `"editorial"` classification requires crawl data (checking if a domain has articles/blog structure with no e-commerce signals) which is not available at discovery time.

**Impact:**
The editorial crawl in `CompetitorCrawler` currently only triggers on `"healthcare"` type entries. Pure editorial domains (health blogs, wellness publications not in the known healthcare set) will be classified as `"brand"` and not crawled for content modeling.

**Future fix:**
After crawling brand-classified domains, post-process crawl results to detect editorial structure (e.g., presence of `/blog/`, `/article/`, author bylines, absence of cart/checkout pages) and reclassify as `"editorial"` in both `discovered_competitors.json` and `competitor_cache.json`.
