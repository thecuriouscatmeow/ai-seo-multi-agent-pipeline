# Phase 8 — Competitor Detection & Discovery
Plan: v2 | Steps: 27–29 | Status: ✅ Complete

## Tasks
- [x] **Step 27** — Build `serp_service.py` using Google Search API (100 free queries/day)
- [x] **Step 28** — Build `competitor_discovery.py` to identify new high-threat domains from keyword gaps
- [x] **Step 29** — Implement `competitor_cache.json` diffing (store previous crawl snapshots for change detection)

## Key Files
- `utils/serp_service.py`
- `agents/competitor_discovery.py`
- `agents/change_detector.py`
- `crawler/competitor_crawler.py`
- `.seo-memory/discovered_competitors.json`
- `.seo-memory/competitor_changes.json`

## Key Files
- `crawler/competitor_crawler.py` (extended)
- `.seo-memory/competitor_cache.json`
- `reports/competitor_reports/`

## Competitor Config Structure
The crawler reads from `brand_competitors` and `product_competitors` in `config.yaml` (not a flat `competitors` list):

- **`brand_competitors`**: Pages crawled for brand-level benchmarking. Tagged `competitor_type: "brand"`, `product_slug: null`.
- **`product_competitors`**: Grouped by `product_slug`. Only the specific `target_urls` are crawled (not the brand's full site). Tagged `competitor_type: "product"`, `product_slug: "{slug}"`.

`CompetitorDiscoveryAgent` builds its `ignored_domains` set by reading both `brand_competitors[].base_url` and `product_competitors[].competitors[].base_url`.

## Intelligence Enhancements (session 10)

### Domain Classification
`CompetitorDiscoveryAgent` now classifies each discovered domain via `utils/domain_classifier.py`:
- Healthcare domains (healthline, webmd, etc.) and ecommerce domains (amazon, flipkart, etc.) are no longer silently discarded — they are discovered, classified as `domain_type: "healthcare" | "ecommerce" | "brand"`, and passed downstream.
- Signal-based fallback when domain is not in known lists (healthcare/ecommerce signals, ≥2 threshold).

### Editorial/Healthcare Competitor Crawl
`crawl_editorial_competitors()` in `competitor_crawler.py` reads `discovered_competitors.json` after discovery and crawls up to 3 example URLs per `editorial` / `healthcare` domain. Pages are tagged `competitor_type: "editorial"` and appended to `competitor_cache.json` (URL-deduplicated via `_append_competitor_cache()`).

**New files:**
- `utils/domain_classifier.py` — domain classifier (pure functions)
- `seo-orchestrator/docs/KNOWN_ISSUES.md` — KI-002: editorial type not emitted yet (post-crawl detection needed)

## Notes
- Depends on Phase 1 crawler being stable.
- Can be developed in parallel with Phases 4–6 if desired.
- Editorial crawl runs automatically at end of `crawl_competitors()` if `discovered_competitors.json` exists.
